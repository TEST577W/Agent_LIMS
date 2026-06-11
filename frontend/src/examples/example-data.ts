/**
 * 示例数据 - 用于开发和测试
 */

// 示例会话数据
export const exampleSessions = [
  {
    id: 'session-1',
    createdAt: '2024-01-15T10:30:00Z',
    updatedAt: '2024-01-15T11:45:00Z',
    metadata: {
      title: 'React 性能优化讨论',
      model: 'gpt-4',
    },
  },
  {
    id: 'session-2',
    createdAt: '2024-01-14T14:20:00Z',
    updatedAt: '2024-01-14T15:30:00Z',
    metadata: {
      title: 'TypeScript 类型体操',
      model: 'gpt-4',
    },
  },
  {
    id: 'session-3',
    createdAt: '2024-01-13T09:00:00Z',
    updatedAt: '2024-01-13T10:15:00Z',
    metadata: {
      title: 'Python 数据分析',
      model: 'gpt-3.5-turbo',
    },
  },
]

// 示例消息数据
export const exampleMessages = [
  {
    id: 'msg-1',
    role: 'user' as const,
    content: '如何优化 React 应用的性能？',
    timestamp: '2024-01-15T10:30:00Z',
  },
  {
    id: 'msg-2',
    role: 'assistant' as const,
    content: `React 性能优化可以从以下几个方面入手：

1. **使用 React.memo**：避免不必要的重新渲染
   \`\`\`jsx
   const MyComponent = React.memo(({ data }) => {
     return <div>{data}</div>
   })
   \`\`\`

2. **使用 useMemo 和 useCallback**：缓存计算结果和回调函数
   \`\`\`jsx
   const memoizedValue = useMemo(() => computeExpensiveValue(a, b), [a, b])
   const memoizedCallback = useCallback(() => { doSomething(a, b) }, [a, b])
   \`\`\`

3. **代码分割**：使用 React.lazy 和 Suspense 进行懒加载
   \`\`\`jsx
   const LazyComponent = React.lazy(() => import('./LazyComponent'))
   \`\`\`

4. **虚拟化长列表**：使用 react-window 或 react-virtualized
5. **避免内联函数和对象**：在 render 方法中避免创建新的引用`,
    timestamp: '2024-01-15T10:31:00Z',
  },
  {
    id: 'msg-3',
    role: 'user' as const,
    content: '能详细解释一下 useMemo 和 useCallback 的区别吗？',
    timestamp: '2024-01-15T10:35:00Z',
  },
  {
    id: 'msg-4',
    role: 'assistant' as const,
    content: `**useMemo** 和 **useCallback** 的主要区别：

### useMemo
- 用于缓存**计算结果**
- 返回缓存的**值**
- 适用场景：昂贵的计算、数据转换

\`\`\`jsx
const expensiveValue = useMemo(() => {
  // 复杂计算
  return heavyComputation(data)
}, [data])
\`\`\`

### useCallback
- 用于缓存**函数引用**
- 返回缓存的**函数**
- 适用场景：传递给子组件的回调、依赖函数引用的副作用

\`\`\`jsx
const handleClick = useCallback(() => {
  console.log('Clicked:', id)
}, [id])
\`\`\`

### 关系
\`useCallback(fn, deps)\` 等价于 \`useMemo(() => fn, deps)\`

选择建议：
- 需要缓存值 → useMemo
- 需要缓存函数 → useCallback`,
    timestamp: '2024-01-15T10:36:00Z',
  },
]

// 示例工具数据
export const exampleTools = [
  {
    id: 'tool-1',
    name: 'web_search',
    description: '搜索互联网获取实时信息',
    parameters: {
      type: 'object',
      properties: {
        query: {
          type: 'string',
          description: '搜索查询关键词',
        },
        limit: {
          type: 'number',
          description: '返回结果数量',
          default: 5,
        },
      },
      required: ['query'],
    },
    enabled: true,
  },
  {
    id: 'tool-2',
    name: 'code_executor',
    description: '执行 Python 代码并返回结果',
    parameters: {
      type: 'object',
      properties: {
        code: {
          type: 'string',
          description: '要执行的 Python 代码',
        },
        timeout: {
          type: 'number',
          description: '执行超时时间（秒）',
          default: 30,
        },
      },
      required: ['code'],
    },
    enabled: true,
  },
  {
    id: 'tool-3',
    name: 'file_reader',
    description: '读取文件内容',
    parameters: {
      type: 'object',
      properties: {
        file_path: {
          type: 'string',
          description: '文件路径',
        },
        encoding: {
          type: 'string',
          description: '文件编码',
          default: 'utf-8',
        },
      },
      required: ['file_path'],
    },
    enabled: false,
  },
  {
    id: 'tool-4',
    name: 'database_query',
    description: '执行数据库查询',
    parameters: {
      type: 'object',
      properties: {
        query: {
          type: 'string',
          description: 'SQL 查询语句',
        },
        database: {
          type: 'string',
          description: '数据库名称',
        },
      },
      required: ['query', 'database'],
    },
    enabled: false,
  },
]

// 示例知识库数据
export const exampleKnowledgeBases = [
  {
    id: 'kb-1',
    name: '技术文档库',
    description: '包含 React、TypeScript、Python 等技术文档',
    documentCount: 45,
    createdAt: '2024-01-10T08:00:00Z',
    updatedAt: '2024-01-15T14:30:00Z',
  },
  {
    id: 'kb-2',
    name: '产品需求文档',
    description: '产品 PRD 和设计文档',
    documentCount: 12,
    createdAt: '2024-01-08T10:00:00Z',
    updatedAt: '2024-01-12T16:45:00Z',
  },
]

// 示例插件数据
export const examplePlugins = [
  {
    id: 'plugin-1',
    name: '翻译助手',
    description: '支持多语言翻译',
    version: '1.2.0',
    enabled: true,
    author: 'LIMS Team',
  },
  {
    id: 'plugin-2',
    name: '代码格式化',
    description: '自动格式化代码片段',
    version: '2.0.1',
    enabled: true,
    author: 'Community',
  },
  {
    id: 'plugin-3',
    name: '图表生成',
    description: '根据数据生成可视化图表',
    version: '1.0.0',
    enabled: false,
    author: 'LIMS Team',
  },
]

// 示例模型数据
export const exampleModels = [
  {
    id: 'gpt-4',
    name: 'GPT-4',
    description: '最强大的模型，适合复杂任务',
    maxTokens: 8192,
    pricing: {
      input: 0.03,
      output: 0.06,
    },
  },
  {
    id: 'gpt-3.5-turbo',
    name: 'GPT-3.5 Turbo',
    description: '快速且经济，适合日常对话',
    maxTokens: 4096,
    pricing: {
      input: 0.0015,
      output: 0.002,
    },
  },
  {
    id: 'claude-3-opus',
    name: 'Claude 3 Opus',
    description: 'Anthropic 最强大的模型',
    maxTokens: 100000,
    pricing: {
      input: 0.015,
      output: 0.075,
    },
  },
]
