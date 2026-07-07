from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Team Task Manager API")

tasks_db: List[Dict[str, Any]] = [
    {
        "id": 1, 
        "title": "Thiet ke database Shop AI", 
        "description": "Xay dung bang va toi uu index", 
        "assignee": "QuyDev", 
        "priority": 1, 
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2, 
        "title": "Code bo API Authen", 
        "description": "Trien khai filter verify JWT token", 
        "assignee": "FixerQ", 
        "priority": 2, 
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]

class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)  # Bắt buộc nhập, không được rỗng
    assignee: str = Field(..., min_length=1)
    priority: int = Field(..., ge=1, le=5)

    @property
    def clean_assignee(self) -> str:
        return self.assignee.strip()

class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(..., min_length=1)

def create_unified_response(
    status_code: int, 
    message: str, 
    data: Any = None, 
    error: Optional[str] = None, 
    path: str = ""
) -> JSONResponse:
    payload = {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "path": path
    }
    return JSONResponse(status_code=status_code, content=payload)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return create_unified_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
        error="ERR-VAL-422: Validation error at Request Body fields constraint layout.",
        path=request.url.path
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return create_unified_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Hệ thống gặp sự cố bất ngờ, vui lòng thử lại sau!",
        error=f"ERR-SYS-500: {str(exc)}",
        path=request.url.path
    )

def calculate_team_metrics() -> Tuple[int, int, float]:
    """
    Tính toán thuần túy các chỉ số hiệu suất của team.
    Trả về Tuple: (tổng_số_công_việc, số_lượng_việc_đã_hoàn_thành, tỷ_lệ_hoàn_thành_phần_trăm)
    """
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return 0, 0, 0.0
        
    completed_tasks = sum(1 for task in tasks_db if task["status"] == "done")
    completion_rate_percentage = round((completed_tasks / total_tasks) * 100, 2)
    return total_tasks, completed_tasks, completion_rate_percentage


@app.get("/tasks")
def get_all_tasks(request: Request, status: Optional[str] = None):
    if status:
        filtered_tasks = [task for task in tasks_db if task["status"].lower() == status.lower()]
    else:
        filtered_tasks = tasks_db
        
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Lấy danh sách công việc thành công!",
        data=filtered_tasks,
        path=request.url.path
    )

@app.post("/tasks")
def create_task(request: Request, task_in: TaskCreateSchema):
    # Kiểm tra trùng tiêu đề công việc (Loại bỏ khoảng trắng thừa khi so sánh)
    title_exists = any(task["title"].strip().lower() == task_in.title.strip().lower() for task in tasks_db)
    if title_exists:
        return create_unified_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!",
            error="ERR-TASK-01: Task conflict: Title field duplicates an existing record.",
            path=request.url.path
        )
    

    max_id = max([task["id"] for task in tasks_db]) if tasks_db else 0
    new_id = max_id + 1
    
    new_task = {
        "id": new_id,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.clean_assignee,
        "priority": task_in.priority,
        "status": "todo",  # Mặc định ban đầu
        "created_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    }
    
    tasks_db.append(new_task)
    
    return create_unified_response(
        status_code=status.HTTP_201_CREATED,
        message="Khởi tạo công việc mới thành công!",
        data=new_task,
        path=request.url.path
    )

@app.put("/tasks/{task_id}")
def update_task_status(request: Request, task_id: int, status_in: TaskStatusUpdateSchema):
    target_task = next((task for task in tasks_db if task["id"] == task_id), None)
    
    if not target_task:
        return create_unified_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message=f"Lỗi: Không tìm thấy công việc với mã ID {task_id}!",
            error=f"ERR-TASK-03: Resource not found for identifier: ID {task_id}.",
            path=request.url.path
        )

    if target_task["status"] == "done":
        return create_unified_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Lỗi: Không thể thay đổi trạng thái của một công việc đã hoàn thành!",
            error="ERR-TASK-04: Task is already marked as 'done' and locked from modifications.",
            path=request.url.path
        )
        
    target_task["status"] = status_in.status
    
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Cập nhật tiến độ công việc thành công!",
        data=target_task,
        path=request.url.path
    )
@app.get("/tasks/analytics/dashboard")
def get_dashboard_analytics(request: Request):
    total_tasks, completed_tasks, completion_rate_percentage = calculate_team_metrics()
    dashboard_data = {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate_percentage": completion_rate_percentage
    }
    
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Lấy số liệu thống kê hiệu suất nhóm thành công!",
        data=dashboard_data,
        path=request.url.path
    )