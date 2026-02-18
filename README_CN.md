# Job Hunting Career Scraper (职位收割机)

> **“我意识到，有多少优质职位其实并没有发布在 BOSS 直聘或猎聘这样的主流平台上。我决定开发这个应用，直接从‘事实来源’——也就是公司官网的招聘门户——抓取职位。一手信息，拒绝虚假，而且立志比 OpenClaw 更好用。”**

一个现代化、高性能的职位抓取自动化工具，旨在从各大公司招聘门户网站抓取并跟踪职位发布。基于 **FastAPI**、**Playwright** 构建，并拥有精美的 **玻璃拟态 (Glassmorphism)** 界面。

## 🚀 功能特性

- **自动化抓取**：利用 Playwright 导航复杂的重 JS 招聘网站。
- **智能翻页**：自动检测并处理各种布局的翻页逻辑。
- **任务管理**：内存任务注册表，支持处理多个并发爬虫。
- **数据导入**：支持通过 Excel 批量导入公司和招聘网页 URL。
- **精美 UI**：专业的高端界面，配有交互式日志和实时状态更新。
- **SQLite 存储**：为公司信息和抓取到的职位列表提供持久化存储。
- **跨平台支持**：为 Windows 环境提供易用的批处理脚本。

---

## 🛠️ 技术栈

### 后端

- **框架**：FastAPI (Python)
- **浏览器自动化**：Playwright
- **数据库**：SQLite (通过 `aiosqlite`)
- **JSON 验证**：Pydantic
- **数据处理**：Pandas (用于 Excel 导入)

### 前端

- **结构**：语义化 HTML5
- **样式**：原生 CSS (现代设计模式、玻璃拟态、Google 字体 - Inter/Outfit)
- **逻辑**：原生 JavaScript
- **图标**：Lucide Icons

---

## 📁 项目结构

```text
jobhunting/
├── backend/
│   ├── core/
│   │   ├── app.py              # FastAPI 主应用
│   │   ├── import_data.py      # Excel 导入工具
│   │   ├── run_backend.py      # 后端启动入口
│   │   ├── requirements.txt    # Python 依赖
│   │   └── career.db           # SQLite 数据库
│   ├── debug_pagination.py     # 选择器测试工具
│   └── venv/                   # Python 虚拟环境
├── frontend/
│   └── index.html              # 单页面应用前端
├── backend.bat                 # Windows 启动后端脚本
├── frontend.bat                # Windows 打开前端脚本
└── README_CN.md                # 也就是这里！
```

---

## 🏁 快速入门

### 前置条件

- [Python 3.9+](https://www.python.org/downloads/)
- Playwright 浏览器：`playwright install chromium`

### 环境配置

1. **克隆仓库**：

   ```bash
   git clone <repository-url>
   cd jobhunting
   ```

2. **后端配置**：
   创建虚拟环境并安装依赖：

   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   pip install -r core/requirements.txt
   playwright install chromium
   ```

3. **初始化数据库**：
   数据库将在首次运行时自动初始化。如需导入初始数据：
   ```bash
   cd core
   python import_data.py ../data/JobSummary.xlsx
   ```

---

## 🏃 运行应用

### 使用批处理脚本 (Windows 推荐)

- **启动后端**：双击 `backend.bat`。这将在 `http://localhost:8000` 启动 Uvicorn 服务器。
- **启动前端**：双击 `frontend.bat`。这将在默认浏览器中打开 UI。

### 手动启动

**后端**：

```bash
cd backend/core
python run_backend.py
```

**前端**：
直接在浏览器中打开 `frontend/index.html`。

---

## 📖 使用指南

**Career Harvester** 网页界面旨在提供简洁而强大的操作体验。

### 1. 身份验证

打开应用后，系统会提示您输入 **DeepSeek API Key**。AI 将使用该 Key 解析网页 HTML 结构并提取统一的职位数据。Key 仅存储在当前会话中。

### 2. 管理目标

- **单个添加**：点击 **+ NEW** 手动添加公司名称及其招聘门户 URL。
- **批量导入**：点击 **IMPORT** 上传 Excel 文件。文件应包含 `name` 和 `career_url` 列。

### 3. 抓取控制

- **最大页数**：使用滑块设置每个爬虫的抓取深度（默认 100 页，最高 500 页）。
- **启动单个**：点击公司卡片上的 🔄 图标开始抓取该公司。
- **运行全部**：点击 **RUN ALL QUEUES** 自动按顺序抓取列表中的所有公司。
- **暂停/停止**：任务运行时，可以使用控制栏暂停或完全停止进程。

### 4. 查看与导出结果

- **实时日志**：通过底部的终端查看 Playwright 的导航过程和 AI 的职位提取状态。
- **职位表格**：查看提取的标题、地点和日期。点击 **REFRESH** 从数据库拉取最新数据。
- **导出**：点击 **EXPORT XLSX** 将当前可见的所有职位数据下载到电子表格中。

---

## ⚙️ 配置参数

可以通过环境变量调整系统性能：

| 变量              | 描述                     | 默认值      |
| :---------------- | :----------------------- | :---------- |
| `APP_TOKEN`       | API 请求的安全令牌       | `changeme`  |
| `MAX_CONCURRENT`  | 最大并发浏览器实例数     | `5`         |
| `TASK_TTL`        | 任务自动清理前的存活秒数 | `600`       |
| `NAV_TIMEOUT`     | 浏览器导航超时时间 (ms)  | `30000`     |
| `FRONTEND_ORIGIN` | CORS 允许的源            | `*`         |
| `DB_PATH`         | SQLite 数据库文件路径    | `career.db` |

### 💰 Token 使用与成本

由于该工具将完整的网页 HTML 发送给 DeepSeek 进行高精度解析，因此会消耗一定数量的 Token。

- **费用估算**：经过实测，平均每页的成本约为 **0.4 元人民币**。
- **建议**：您可以通过界面上的“最大抓取页数”滑块来控制每个公司的抓取预算。

---

## 🤖 自动化策略

系统采用多种技术绕过常见的机器人检测：

- **隐身初始化**：禁用 `navigator.webdriver` 并使用自定义 User-Agent。
- **SPA 韧性**：通过跟踪 DOM 变化和网络空闲状态（而非仅 URL 变化）来处理单页面应用。
- **智能点击**：实现三级点击策略（普通点击 → 强制点击 → JavaScript 执行）。
- **规则翻页**：内置 60 多个常用翻页选择器（中英文/图标），实现零配置导航。

---

## 📊 数据库结构

### `companies` 表

跟踪目标公司的招聘网页。

- `company_id`: UUID 主键。
- `name`: 公司名称。
- `career_url`: 抓取的入口 URL。
- `status`: 跟踪状态 (`pending`, `ok`, `error`)。
- `last_scraped`: ISO 时间戳。

### `jobs` Table

存储收获的职位列表。

- `company`: 来源公司名称。
- `job_title`: 职位标题。
- `location`: 工作地点。
- `department`: 部门。
- `launch_date` / `expiry_date`: 发布/截止日期。
- `source_url`: 职位所在的详情页/列表页 URL。
- `apply_url`: 直接申请链接。
- `raw_json`: 存储所有原始数据，以便未来扩展使用。

---

## 🗺️ 未来计划 (TODO)

- [ ] **无限滚动支持**：处理那些通过滚动页面自动加载职位（而非翻页按钮）的网站。
- [ ] **分布式任务架构**：部署到小型服务器集群，建立共享任务机制（去中心化），让活跃用户分摊 API 成本。
- [ ] **多智能体协作**：支持多个抓取任务协同进行大规模的人才搜索。

---

## ☕ 赞助与支持

如果这个项目帮助您找到了心仪的工作，欢迎支持它的后续开发！我非常乐意接受捐赠或赞助，以维持服务器运行并开发共享基础设施。

---

## 🛡️ 许可协议

[MIT License](LICENSE)
