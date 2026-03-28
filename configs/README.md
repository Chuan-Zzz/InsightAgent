# 微博爬虫分析 Agent - 配置说明

## 环境变量配置

在项目根目录创建 `.env` 文件，参考 `.env.example`：

```bash
# 微博 Cookie（必需）
WEIBO_COOKIE=your_cookie_here

# LLM API Key（必需）
DASHSCOPE_API_KEY=your_api_key_here
```

## 获取 Cookie

1. 浏览器打开 https://weibo.com/
2. 登录账号
3. F12 打开开发者工具
4. Network -> 任意请求 -> Headers -> Request Headers
5. 复制 Cookie 值

## 搜索参数

Agent 会根据用户输入自动提取以下参数：

### 时间范围
- "近一个月" → 30 天
- "近两周" → 14 天
- "近三天" → 3 天

### 微博类型
- 0: 全部微博
- 1: 原创微博
- 2: 热门微博
- 3: 关注人微博
- 4: 认证用户微博
- 5: 媒体微博（新闻相关）
- 6: 观点微博

### 内容筛选
- 0: 不筛选
- 1: 包含图片
- 2: 包含视频
- 3: 包含音乐
- 4: 包含短链接
