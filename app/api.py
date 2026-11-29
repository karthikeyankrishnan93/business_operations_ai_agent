from app.task3_approval_workflow import app
from app.task5_reasoning_ui import router as reasoning_ui_router

app.include_router(reasoning_ui_router)