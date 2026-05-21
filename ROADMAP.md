# ROADMAP

## 待实现

### 微信 ClawBot 接入
- 通过腾讯微信 ClawBot 插件（iLink 协议）接入微信个人号
- 用户在微信中发送试卷图片 → 自动 OCR 识别 → 评分 → 回复结果
- 支持微信消息类型：图片消息（试卷上传）、文本消息（查询分析）
- 会话管理：24h 有效期自动重连，token 续期
- 参考：`@tencent-weixin/openclaw-weixin` SDK

### DeepSeek API AI 分析
- 接入 DeepSeek API 进行自然语言分析
- 功能：
  - 考试结果 AI 点评（自然语言总结班级表现、薄弱环节）
  - 教学建议（根据错题分布推荐复习重点）
  - 学生个性化评语生成
  - 家长报告自动生成
- 配置项：DEEPSEEK_API_KEY, DEEPSEEK_MODEL (deepseek-chat)

### Agent 化改造
- 整个服务作为 Agent 运行：
  - 微信消息 = Observation
  - OCR + DeepSeek = Reasoning/Thinking
  - 评分 + 分析 + 回复 = Action
- 理想形态：微信发一张试卷 → Agent 自动完成识别、评分、分析全流程并返回
