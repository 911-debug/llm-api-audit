# llm-api-audit

轻量级、**零第三方依赖（仅 Python 标准库）** 的大模型 API 接口自查与计费复算工具箱，适用于 OpenAI 兼容接口（`/v1/chat/completions`、`/v1/responses`）与 Anthropic 兼容接口（`/v1/messages`）。

日常接入多模型网关或聚合 API 时，最常见的三个工程问题：
1. **隐藏指令注水（Hidden Prompt Injection）**：只发一句 `Reply OK`，返回的 `prompt_tokens` / `input_tokens` 却高达数千 Token，长期按量调用成本成倍放大。
2. **Prompt Cache 计费对不上账**：OpenAI `cached_tokens` 与 Anthropic `cache_creation_input_tokens` / `cache_read_input_tokens` 拆项规则不同，容易漏算或重复计费。
3. **峰谷时段与多币种成本核算繁琐**：DeepSeek 等模型分标准/优惠时段计费，人工核对账单耗时易错。

> **免安装网页版复算工具**：如果只想在浏览器里快速复算缓存命中率、多模型账单和配置排障清单（纯静态单页、离线可用、无需登录），可以直接使用在线公开指南页：
> 👉 **[TransitHub 公开指南与离线计费复算器](https://api-transithub.site:30001/go/github)**

---

## 工具清单

### 1. `audit_injection.py` — 最小请求探针（测延迟 + 隐藏 Token 注水）

发送最小化极简请求，检查接口实际计入的输入/缓存/输出 Token 数，快速识别是否存在隐藏系统提示词注入。

```bash
# OpenAI Chat Completions 兼容接口
python audit_injection.py \
  --protocol openai-chat \
  --base-url https://your-api-endpoint.example/v1 \
  --api-key "$API_KEY" \
  --model gpt-4o-mini

# OpenAI Responses 接口
python audit_injection.py \
  --protocol openai-responses \
  --base-url https://your-api-endpoint.example/v1 \
  --api-key "$API_KEY" \
  --model gpt-5

# Anthropic Messages 接口（Claude Code 等）
python audit_injection.py \
  --protocol anthropic \
  --base-url https://your-api-endpoint.example/v1 \
  --api-key "$API_KEY" \
  --model claude-sonnet-4-5
```

判定参考：
- 正常无注入单句输入通常在 `8 ~ 35` input tokens 之间；
- 若实测 `input_tokens > 100` 且未传任何 `system` / `instructions`，脚本会直接给出 `WARNING_POSSIBLE_HIDDEN_INJECTION` 告警并打印 `cached_tokens` 占比。

---

### 2. `calc_cache_cost.py` — OpenAI / Anthropic 缓存计费复算器

把任意接口返回的 `usage` JSON 传入脚本，结合单价（每百万 Token 价格）与折扣倍率，自动还原精确费用。

```bash
# 示例：复算 Anthropic 缓存命中请求
python calc_cache_cost.py \
  --protocol anthropic \
  --input-price 3.0 \
  --output-price 15.0 \
  --usage '{"input_tokens": 1200, "cache_creation_input_tokens": 4000, "cache_read_input_tokens": 18000, "output_tokens": 650}'

# 示例：复算 OpenAI 缓存命中请求（按 50% 缓存读取价）
python calc_cache_cost.py \
  --protocol openai \
  --input-price 2.5 \
  --output-price 10.0 \
  --cache-read-factor 0.5 \
  --usage '{"prompt_tokens": 20000, "completion_tokens": 800, "prompt_tokens_details": {"cached_tokens": 16000}}'
```

---

## 环境要求

- Python 3.9+
- 无需 `pip install` 任何第三方依赖（全部使用 `urllib` / `json` / `argparse` 标准库）

## 安全说明

- 所有脚本仅在你本地运行，不会上传任何 API Key 或请求内容。
- 建议使用最小权限 Key 进行单次探测。

## License

MIT
