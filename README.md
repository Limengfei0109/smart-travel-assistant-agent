# 智能旅行助手 Agent（前后端）
核心功能：

- Pydantic 数据模型（`TripPlanRequest` / `TripPlan`）
- 多 Agent 编排（景点、天气、酒店、行程规划）
- FastAPI 接口：`POST /api/trip/plan`
- Vue3 + TypeScript 前端（Vite + Ant Design Vue）
- 地图可视化（可选 AMap Web Key）
- 行程编辑、预算展示、导出图片/PDF、侧边导航

## 目录

- `backend/app/models/schemas.py`：数据模型
- `backend/app/services/amap_service.py`：高德 API 封装 + mock 回退
- `backend/app/services/unsplash_service.py`：图片搜索
- `backend/app/agents/trip_planner_agent.py`：多 Agent 协作编排
- `backend/app/api/routes/trip.py`：旅行规划路由
- `backend/app/api/main.py`：应用入口
- `frontend/src/views/Home.vue`：首页表单与加载进度
- `frontend/src/views/Result.vue`：结果页（预算、地图、编辑、导出、导航）
- `frontend/src/services/api.ts`：Axios API 封装
- `frontend/src/types/index.ts`：TypeScript 类型定义
- `frontend/src/router/index.ts`：路由配置

## 后端启动

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python run.py
```

启动后：

- 健康检查：`GET http://localhost:8000/health`
- Swagger：`http://localhost:8000/docs`
- 前端页面（构建后）：`http://localhost:8000/app`
- 核心接口：`POST http://localhost:8000/api/trip/plan`

## 前端（Node）

标准 Node 环境：

```bash
cd frontend
npm install
npm run dev
```

构建并交给后端 `/app` 托管：

```bash
cd frontend
npm run build
```

如果本机没有可用 `npm`，可用项目内置 npm CLI（本项目已实际使用）：

```bash
cd frontend
"C:\Users\Lenovo\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe" "..\.tools\npm\package\bin\npm-cli.js" install
"C:\Users\Lenovo\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe" "..\.tools\npm\package\bin\npm-cli.js" run build
```

## 请求示例

```json
{
  "city": "北京",
  "start_date": "2026-06-01",
  "end_date": "2026-06-03",
  "days": 3,
  "preferences": "历史文化,美食",
  "budget": "中等",
  "transportation": "公共交通",
  "accommodation": "经济型酒店"
}
```
