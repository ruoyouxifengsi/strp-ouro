# 离线部署与复现

[返回架构与结果](README.md)

## 1. 核对平台与版本

服务器为 Ubuntu 22.04.5 x86_64，双 RTX 4090，实测只用 GPU 0。驱动 580.105.08 报告支持 CUDA 13.0，系统 Toolkit 为 12.6.20。系统 Python 3.10.12、Conda 24.1.2，项目环境 Python 3.11.7、uv 0.9.25、torch 2.9.0+cu128、Transformers 4.57.1。未修改公共环境。

[Ouro 项目页](https://ouro-llm.github.io/) 说明 v0.11.1 首次原生支持 Ouro。[vLLM 注册表](https://github.com/vllm-project/vllm/blob/v0.11.1/vllm/model_executor/models/registry.py) 包含 OuroForCausalLM。[该版安装文档](https://github.com/vllm-project/vllm/blob/v0.11.1/docs/getting_started/installation/gpu.cuda.inc.md) 推荐 `uv pip install vllm --torch-backend=auto`，预编译包使用 CUDA 12.8。官方服务入口为 `vllm serve ByteDance/Ouro-1.4B --trust-remote-code`。

本次服务器直连软件源出现 TLS 证书错误，因此用联网电脑下载校验，再上传离线安装。以下脚本将实测命令改为相对路径，移除了固定主机与自动上传。公开版已做静态检查，未在新机器完整重装。

## 2. 服务器准备

两端各准备一份仓库，命令从仓库根目录执行。先确认账号配额、GPU 使用权限和两块磁盘空间。

```bash
nvidia-smi
df -h . /tmp
nvcc --version
python3 -V
conda --version
uv --version
export CONDA_BASE="$(conda info --base)"
export STAGE="/替换为数据盘个人目录/strp-stage"
mkdir -p "$STAGE" logs
df -h . "$STAGE"
conda create --offline -p "$PWD/env" python=3.11 -y
```

实测系统盘可用 23 GiB，数据盘可用 24 GiB。环境约 9.7 GiB，模型约 2.7 GiB，数据盘临时安装包和缓存约 14.2 GiB。预留额外空间。离线创建依赖已有 Conda 缓存，若缺包须先准备对应包或在可信网络中创建环境。

## 3. 联网电脑准备文件

使用 Python 3.12、requests、packaging。下载目标为 Linux x86_64、glibc 2.35、CPython 3.11。依赖锁使用 uv 0.13.15 按发布当周的可用版本解析，原命令见 requirements.txt 文件头。模型固定提交为 `574fa66cb8bf5abdc979642d01cf2b79b16bfab1`。

```bash
python download_model.py
python download_wheels.py
```

下载脚本核对 Hugging Face Git blob、LFS 或 PyPI SHA-256。将 model 目录传到服务器仓库根目录，wheels 和 wheels.sha256 传到服务器 STAGE 目录。保留服务器仓库自带的原始校验清单。仅通过自己的 SSH 连接传输。仓库不包含模型权重和离线包。

## 4. 服务器安装

沿用步骤 2 的环境变量，在同一终端执行。先确认来源可信，再启用模型自定义配置代码。

```bash
set -eo pipefail
sha256sum -c model.sha256
cmp wheels.sha256 "$STAGE/wheels.sha256"
bash install.sh 2>&1 | tee logs/install.log
```

install.sh 核对 153 个 wheel 后使用 uv 离线安装。实测 155 个已安装包通过依赖检查。模型 10 个文件校验通过。正式环境与模型均在仓库根目录下的独立子目录中。

## 5. 启动、请求与退出

先按所在集群规则获得空闲 GPU。检查 PCI 总线顺序和可见设备，脚本针对本次两张卡顺序一致、未受调度器重映射的主机，不能代替资源分配。首次尝试用设备 UUID 时 vLLM 0.11.1 的整数解析失败，核对顺序后改用数字编号。

```bash
nvidia-smi --query-gpu=index,pci.bus_id,memory.used --format=csv
bash serve.sh 0 2>&1 | tee logs/service.log
```

本次只监听回环地址，显存比例 0.45，最多两条序列。原始上下文上限 65536，验证时限制为 2048，使用 eager 模式关闭 CUDA Graph。没有做吞吐量优化。等待 Application startup complete 后，在第二个终端进入仓库执行：

```bash
curl -fsS http://127.0.0.1:18471/health
bash test.sh
```

检查 logs/response.json 中的文本和用量。首次请求见 [原始请求体](request.json)。用 Ctrl+C 停止前台服务，再执行 nvidia-smi 确认释放。本次后台测试结束时发送 SIGTERM，日志出现 NCCL 进程组销毁警告，服务已退出，GPU 0 显存回到 15 MiB。清理本次临时安装副本后系统盘剩约 11 GiB，数据盘剩约 24 GiB。
