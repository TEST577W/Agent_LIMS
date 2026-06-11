# LIMS 前端应用

一个基于 React + TypeScript + Vite 构建的现代化前端应用，用于智能对话与知识管理系统。

## 🚀 技术栈

- **框架**: React 18.3
- **构建工具**: Vite 5.2
- **语言**: TypeScript 5.4
- **路由**: React Router v6
- **状态管理**: Zustand
- **样式**: Tailwind CSS 3.4
- **UI 组件**: Lucide React (图标)
- **HTTP 客户端**: Axios
- **Markdown 渲染**: React Markdown
- **代码高亮**: React Syntax Highlighter

## 📦 项目结构

```
frontend/
├── public/              # 静态资源
├── src/
│   ├── api/            # API 接口封装
│   │   ├── agent.ts    # Agent API
│   │   ├── client.ts   # HTTP 客户端
│   │   ├── rag.ts      # RAG API
│   │   └── stream.ts   # 流式请求处理
│   ├── components/     # React 组件
│   │   ├── chat/       # 聊天相关组件
│   │   ├── knowledge-base/ # 知识库组件
│   │   ├── layout/     # 布局组件
│   │   ├── model/      # 模型选择组件
│   │   ├── plugin/     # 插件组件
│   │   ├── reasoning/  # 推理过程组件
│   │   ├── session/    # 会话组件
│   │   ├── tool/       # 工具组件
│   │   ├── ui/         # 通用 UI 组件
│   │   └── ErrorBoundary.tsx # 错误边界
│   ├── config/         # 配置文件
│   ├── examples/       # 示例数据
│   ├── hooks/          # 自定义 Hooks
│   ├── pages/          # 页面组件
│   ├── stores/         # Zustand 状态管理
│   ├── styles/         # 样式文件
│   ├── types/          # TypeScript 类型定义
│   ├── utils/          # 工具函数
│   ├── App.tsx         # 应用入口
│   └── main.tsx        # React 挂载点
├── .env.example        # 环境变量示例
├── package.json        # 项目依赖
├── tailwind.config.js  # Tailwind 配置
├── tsconfig.json       # TypeScript 配置
└── vite.config.ts      # Vite 配置
```

## 🛠️ 安装与运行

### 前置要求

- Node.js >= 16.0.0
- npm >= 7.0.0 或 yarn >= 1.22.0

### 安装依赖

```bash
npm install
# 或
yarn install
```

### 配置环境变量

复制 `.env.example` 文件为 `.env` 并配置：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
# API 基础 URL
VITE_API_BASE_URL=http://localhost:8000

# API Key（可选）
VITE_API_KEY=your-api-key-here

# 应用标题
VITE_APP_TITLE=LIMS 前端应用
```

### 开发模式

```bash
npm run dev
# 或
yarn dev
```

应用将在 `http://localhost:3000` 启动。

### 生产构建

```bash
npm run build
# 或
yarn build
```

构建产物将输出到 `dist/` 目录。

### 预览生产构建

```bash
npm run preview
# 或
yarn preview
```

## 📝 开发指南

### 代码规范

项目使用 ESLint 和 Prettier 进行代码规范检查：

```bash
# 运行 ESLint 检查
npm run lint

# 格式化代码
npm run format

# TypeScript 类型检查
npm run typecheck
```

### 组件开发

1. **创建新组件**：在 `src/components/` 对应目录下创建组件
2. **使用 TypeScript**：为组件添加类型定义
3. **遵循命名规范**：组件使用 PascalCase，文件使用 camelCase
4. **添加 ARIA 标签**：确保组件无障碍访问

### 状态管理

使用 Zustand 进行状态管理：

```typescript
// stores/exampleStore.ts
import { create } from 'zustand'

interface ExampleState {
  count: number
  increment: () => void
}

export const useExampleStore = create<ExampleState>((set) => ({
  count: 0,
  increment: () => set((state) => ({ count: state.count + 1 })),
}))
```

### API 调用

使用封装的 API 客户端：

```typescript
import { apiClient } from '@/api/client'

// GET 请求
const data = await apiClient.get('/api/endpoint')

// POST 请求
const result = await apiClient.post('/api/endpoint', { data })
```

### 路由配置

路由已配置懒加载，在 `App.tsx` 中添加新路由：

```typescript
const NewPage = lazy(() => import('./pages/NewPage').then(m => ({ default: m.NewPage })))

// 在路由配置中添加
{
  path: 'new-page',
  element: (
    <Suspense fallback={<PageLoading />}>
      <NewPage />
    </Suspense>
  ),
}
```

## 🎨 样式系统

项目使用 Tailwind CSS 进行样式管理：

- **CSS 变量**：使用 CSS 变量定义主题颜色
- **响应式设计**：支持移动端和桌面端
- **暗色模式**：支持暗色主题切换

### 主题颜色

```css
:root {
  --color-primary: #1890ff;
  --color-bg-primary: #ffffff;
  --color-text-primary: #1f2937;
  /* ... */
}
```

## 🔧 性能优化

### 已实现的优化

1. **路由懒加载**：使用 React.lazy + Suspense 实现代码分割
2. **代码分割**：Vite 自动分割第三方库代码
3. **资源预加载**：在 index.html 中添加预加载提示
4. **图片优化**：使用合适的图片格式和尺寸
5. **CSS 代码分割**：按需加载 CSS

### 优化建议

- 使用 React.memo 避免不必要的重新渲染
- 使用 useMemo 和 useCallback 优化性能
- 虚拟滚动处理长列表
- 图片懒加载

## ♿ 无障碍支持

项目实现了完整的无障碍支持：

- ✅ ARIA 标签
- ✅ 键盘导航
- ✅ Focus 管理
- ✅ 屏幕阅读器支持
- ✅ 颜色对比度符合 WCAG 标准

### 使用无障碍 Hooks

```typescript
import { useFocusTrap } from '@/hooks/useFocusTrap'
import { useAnnouncer } from '@/hooks/useAnnouncer'

// Focus trap
const containerRef = useFocusTrap<HTMLDivElement>(isActive)

// 屏幕阅读器通知
const { announce } = useAnnouncer()
announce('操作成功')
```

## 🐛 错误处理

项目使用 ErrorBoundary 进行错误处理：

- 捕获组件渲染错误
- 显示友好的错误界面
- 记录错误日志
- 支持错误上报

## 📚 主要功能

1. **智能对话**：与 AI 助手进行对话
2. **会话管理**：管理多个对话会话
3. **工具调用**：支持 AI 调用外部工具
4. **知识库管理**：上传和管理知识文档
5. **插件系统**：扩展应用功能
6. **推理过程可视化**：展示 AI 推理步骤

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 🙏 致谢

- [React](https://reactjs.org/)
- [Vite](https://vitejs.dev/)
- [Tailwind CSS](https://tailwindcss.com/)
- [Zustand](https://github.com/pmndrs/zustand)
- [Lucide Icons](https://lucide.dev/)
