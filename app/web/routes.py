"""Web interface routes for ADO Sync Analyzer V2."""

import logging
from typing import Optional
from fastapi import APIRouter, Request, Depends, HTTPException, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories import RepositoryFactory
from app.application.nfr_generator import NFRGenerator
from app.application.test_case_generator import TestCaseGenerator
from app.infrastructure.analysis.service import AnalysisEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/web", tags=["web-interface"])
templates = Jinja2Templates(directory="app/web/templates")


# Dependency functions
async def get_nfr_generator(session: AsyncSession = Depends(get_db_session)) -> NFRGenerator:
    """Get NFRGenerator instance."""
    repository_factory = RepositoryFactory(session)
    analysis_engine = AnalysisEngine(
        analysis_repository=repository_factory.analysis_repository(),
        story_repository=repository_factory.story_repository()
    )
    
    return NFRGenerator(
        analysis_engine=analysis_engine,
        nfr_repository=repository_factory.nfr_repository(),
        story_repository=repository_factory.story_repository()
    )


async def get_test_case_generator(session: AsyncSession = Depends(get_db_session)) -> TestCaseGenerator:
    """Get TestCaseGenerator instance."""
    repository_factory = RepositoryFactory(session)
    analysis_engine = AnalysisEngine(
        analysis_repository=repository_factory.analysis_repository(),
        story_repository=repository_factory.story_repository()
    )
    
    return TestCaseGenerator(
        analysis_engine=analysis_engine,
        test_case_repository=repository_factory.test_case_repository(),
        story_repository=repository_factory.story_repository()
    )


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@router.get("/stories", response_class=HTMLResponse)
async def stories_page(request: Request, session: AsyncSession = Depends(get_db_session)):
    """Stories management page."""
    try:
        repository_factory = RepositoryFactory(session)
        story_repo = repository_factory.story_repository()
        
        # Get parameters from query
        project_id = int(request.query_params.get("project_id", 1))
        page = int(request.query_params.get("page", 1))
        per_page = int(request.query_params.get("per_page", 20))
        
        # Calculate offset
        offset = (page - 1) * per_page
        
        # Get stories for the specified project
        all_stories = await story_repo.get_by_project(project_id)
        total_stories = len(all_stories)
        
        # Paginate stories
        stories = all_stories[offset:offset + per_page]
        
        # Calculate pagination info
        total_pages = (total_stories + per_page - 1) // per_page
        has_prev = page > 1
        has_next = page < total_pages
        
        # Get projects list with real story counts
        import httpx
        try:
            async with httpx.AsyncClient() as client:
                projects_response = await client.get("http://localhost:8000/projects?client_id=1")
                projects_data = projects_response.json()
                
                # Calculate story counts for each project
                projects = []
                for proj in projects_data:
                    # Get story count for this specific project
                    try:
                        count_response = await client.get(f"http://localhost:8000/stories?project_id={proj['id']}")
                        if count_response.status_code == 200:
                            project_stories = count_response.json()
                            actual_count = len(project_stories) if isinstance(project_stories, list) else 0
                        else:
                            actual_count = 0
                    except Exception as count_error:
                        logger.warning(f"Error counting stories for project {proj['id']}: {count_error}")
                        actual_count = 0
                    
                    projects.append({
                        "id": proj['id'],
                        "name": proj['name'],
                        "story_count": actual_count
                    })
                
                # Sort projects by ID
                projects.sort(key=lambda x: x['id'])
                
        except Exception as e:
            logger.error(f"Error loading projects: {e}")
            # Fallback with basic project info
            projects = [
                {"id": 1, "name": "e-pat", "story_count": 329},
                {"id": 2, "name": "detic-engesoftware", "story_count": 331},
                {"id": 3, "name": "fundopem", "story_count": 331}
            ]
        
        return templates.TemplateResponse("stories.html", {
            "request": request,
            "stories": stories,
            "current_project": project_id,
            "projects": projects,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total_stories": total_stories,
                "total_pages": total_pages,
                "has_prev": has_prev,
                "has_next": has_next,
                "prev_page": page - 1 if has_prev else None,
                "next_page": page + 1 if has_next else None
            }
        })
    except Exception as e:
        logger.error(f"Error loading stories page: {e}")
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error": str(e)
        })


@router.get("/nfr", response_class=HTMLResponse)
async def nfr_page(request: Request):
    """NFR Generator page."""
    return templates.TemplateResponse("nfr_generator.html", {"request": request})


@router.post("/nfr/generate", response_class=HTMLResponse)
async def generate_nfr_web(
    request: Request,
    story_id: int = Form(...),
    categories: Optional[str] = Form(None),
    regenerate: bool = Form(False),
    nfr_generator: NFRGenerator = Depends(get_nfr_generator)
):
    """Generate NFRs via web interface."""
    try:
        # Parse categories
        category_list = None
        if categories:
            category_list = [cat.strip() for cat in categories.split(",") if cat.strip()]
        
        # Use simple endpoint for NFR generation
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"http://localhost:8000/sync/stories/{story_id}/nfr",
                json={
                    "categories": category_list,
                    "regenerate": regenerate
                }
            )
            
            if response.status_code != 200:
                raise Exception(f"NFR generation failed: {response.text}")
            
            result = response.json()
            nfrs = result.get("nfrs", [])
            
            # Create summary
            summary = {
                "story_id": story_id,
                "total_nfrs": len(nfrs),
                "categories": list(set(nfr["category"] for nfr in nfrs)),
                "category_counts": {},
                "priority_distribution": {}
            }
            
            for nfr in nfrs:
                cat = nfr["category"]
                priority = nfr.get("priority", "Unknown")
                summary["category_counts"][cat] = summary["category_counts"].get(cat, 0) + 1
                summary["priority_distribution"][priority] = summary["priority_distribution"].get(priority, 0) + 1
        
        # Convert nfrs to objects for template compatibility
        nfr_objects = []
        for nfr in nfrs:
            nfr_obj = type('NFR', (), nfr)()
            nfr_objects.append(nfr_obj)
        
        return templates.TemplateResponse("nfr_results.html", {
            "request": request,
            "nfrs": nfr_objects,
            "summary": summary,
            "story_id": story_id
        })
        
    except Exception as e:
        logger.error(f"Error generating NFRs via web: {e}")
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error": f"Failed to generate NFRs: {str(e)}"
        })


@router.get("/test-cases", response_class=HTMLResponse)
async def test_cases_page(request: Request):
    """Test Cases Generator page."""
    return templates.TemplateResponse("test_case_generator.html", {"request": request})


@router.post("/test-cases/generate", response_class=HTMLResponse)
async def generate_test_cases_web(
    request: Request,
    story_id: int = Form(...),
    test_types: Optional[str] = Form(None),
    regenerate: bool = Form(False),
    test_case_generator: TestCaseGenerator = Depends(get_test_case_generator)
):
    """Generate test cases via web interface."""
    try:
        # Parse test types
        type_list = None
        if test_types:
            type_list = [t.strip() for t in test_types.split(",") if t.strip()]
        
        # Use simple endpoint for test case generation
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"http://localhost:8000/sync/stories/{story_id}/test-cases",
                json={
                    "test_types": type_list,
                    "regenerate": regenerate
                }
            )
            
            if response.status_code != 200:
                raise Exception(f"Test case generation failed: {response.text}")
            
            result = response.json()
            test_cases = result.get("test_cases", [])
            
            # Create summary
            summary = {
                "story_id": story_id,
                "total_test_cases": len(test_cases),
                "test_types": list(set(tc["test_type"] for tc in test_cases)),
                "type_counts": {},
                "priority_distribution": {}
            }
            
            for tc in test_cases:
                test_type = tc["test_type"]
                priority = tc.get("priority", "Unknown")
                summary["type_counts"][test_type] = summary["type_counts"].get(test_type, 0) + 1
                summary["priority_distribution"][priority] = summary["priority_distribution"].get(priority, 0) + 1
        
        # Convert test_cases to objects for template compatibility
        test_case_objects = []
        for tc in test_cases:
            tc_obj = type('TestCase', (), tc)()
            test_case_objects.append(tc_obj)
        
        # Add avg_steps_per_case to summary if missing
        if test_cases:
            total_steps = sum(len(tc.get("steps", [])) for tc in test_cases)
            summary["avg_steps_per_case"] = total_steps / len(test_cases)
        else:
            summary["avg_steps_per_case"] = 0
        
        return templates.TemplateResponse("test_case_results.html", {
            "request": request,
            "test_cases": test_case_objects,
            "summary": summary,
            "story_id": story_id
        })
        
    except Exception as e:
        logger.error(f"Error generating test cases via web: {e}")
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error": f"Failed to generate test cases: {str(e)}"
        })


@router.get("/reports", response_class=HTMLResponse)
async def reports_page(request: Request):
    """Reports page."""
    return templates.TemplateResponse("reports.html", {"request": request})


@router.get("/metrics", response_class=HTMLResponse)
async def metrics_page(request: Request):
    """Metrics page."""
    return templates.TemplateResponse("metrics.html", {"request": request})


@router.get("/analysis", response_class=HTMLResponse)
async def analysis_page(request: Request):
    """Analysis page."""
    return templates.TemplateResponse("analysis.html", {"request": request})


@router.post("/analysis/story", response_class=HTMLResponse)
async def analyze_story_web(
    request: Request,
    story_id: int = Form(...),
    session: AsyncSession = Depends(get_db_session)
):
    """Analyze story via web interface."""
    try:
        repository_factory = RepositoryFactory(session)
        analysis_engine = AnalysisEngine(
            analysis_repository=repository_factory.analysis_repository(),
            story_repository=repository_factory.story_repository()
        )
        
        # Use simple endpoint for analysis
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.post(f\"http://localhost:8000/api/stories/{story_id}/analyze\", json={\n                \"force_invest_analysis\": True\n            })
            
            if response.status_code != 200:
                raise Exception(f"Analysis failed: {response.text}")
            
            analysis = response.json()
        
        return templates.TemplateResponse("analysis_results.html", {
            "request": request,
            "analysis": analysis,
            "story_id": story_id
        })
        
    except Exception as e:
        logger.error(f"Error analyzing story via web: {e}")
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error": f"Failed to analyze story: {str(e)}"
        })