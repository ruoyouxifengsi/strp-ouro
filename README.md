# STRP · Ouro-1.4B 原生推理部署

面向 Loop Transformer 的高性能推理优化研究 · 第一阶段 · 2026-12-13

在单张 RTX 4090 上用 **vLLM 0.11.1** 加载 **ByteDance/Ouro-1.4B**，通过 OpenAI 兼容接口完成一次真实生成。保留上游循环计算与调度逻辑，未修改模型源码。本次验证只检查端到端功能，服务已停止。

[部署与复现](DEPLOY.md) · [启动脚本](serve.sh) · [测试请求](request.json) · [依赖锁定](requirements.txt)

## 部署架构

```mermaid
flowchart TB
  client["服务器本机客户端 · curl"] -->|"POST /v1/chat/completions"| api["vLLM API Server · 127.0.0.1:18471"]
  subgraph env["独立 Conda 环境 · Python 3.11.7"]
    api --> tok["聊天模板与 Tokenizer"]
    tok --> sched["V1 Scheduler · 请求排队与批处理"]
    sched <--> kv["KV Cache Manager · 分配和回收缓存块"]
    sched --> worker["GPU Worker / GPU Model Runner"]
    worker --> ouro["OuroForCausalLM · 24 层共享权重 × 4 轮"]
    ouro --> runtime["PyTorch 2.9.0 + CUDA 12.8 · FlashAttention"]
    ouro --> sample["采样与停止条件"]
    sample -->|"继续解码"| sched
    sample -->|"完成后解码为文本"| api
  end
  files["本地模型目录 · config / tokenizer / safetensors"] -.-> tok
  files -.-> ouro
  runtime --> gpu["单张 RTX 4090 · 24 GiB"]
  api -->|"HTTP 200"| client
```

图中箭头表示逻辑依赖和请求流。调度器为请求安排批次和缓存块，模型执行器在 GPU 上读写实际 KV 张量。首次处理提示词称为 Prefill，随后逐步 Decode。每次模型前向内部都执行 4 轮共享层计算。循环轮次与生成的 token 数是两个独立概念。

## 循环与缓存

[固定版本的模型配置](https://huggingface.co/ByteDance/Ouro-1.4B/blob/574fa66cb8bf5abdc979642d01cf2b79b16bfab1/config.json) 使用 BF16、24 层、16 个 KV 头、每头 128 维、`total_ut_steps=4`。按 [Ouro README](https://huggingface.co/ByteDance/Ouro-1.4B/blob/574fa66cb8bf5abdc979642d01cf2b79b16bfab1/README.md)，vLLM 路径执行全部轮次，不进行自适应提前退出。

每轮复用权重，各轮保留独立 KV 状态。按 BF16 估算每个 token 的缓存量：

```text
2 (K/V) × 24 层 × 4 轮 × 16 头 × 128 维 × 2 字节 = 768 KiB
```

日志给出的 KV 空间为 7.75 GiB，容量为 10,576 tokens。这个数是缓存池总容量，单请求仍受启动参数 2,048 tokens 的限制。模型加载占用 2.6882 GiB。

## 实测结果

| 项目 | 结果 |
|---|---|
| 架构解析 | OuroForCausalLM |
| 注意力后端 | FLASH_ATTN |
| 健康检查、模型列表、聊天接口 | 均返回 HTTP 200 |
| 输入 | What is the capital of France? Answer in one sentence. |
| 输出 | The capital of France is Paris. |
| 用量 | 输入 32，生成 10，合计 42 tokens |
| 停止原因 | stop |

## 后续源码阅读入口

沿着 [请求调度](https://github.com/vllm-project/vllm/blob/v0.11.1/vllm/v1/core/sched/scheduler.py) → [缓存管理](https://github.com/vllm-project/vllm/blob/v0.11.1/vllm/v1/core/kv_cache_manager.py) → [GPU 执行器](https://github.com/vllm-project/vllm/blob/v0.11.1/vllm/v1/worker/gpu_model_runner.py) → [Ouro 循环实现](https://github.com/vllm-project/vllm/blob/v0.11.1/vllm/model_executor/models/ouro.py) 追踪一次请求。所有链接固定到本次部署的版本。
