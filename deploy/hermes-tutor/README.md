# 在 Docker 里跑 Hermes 学伴

Hermes 官方镜像（`nousresearch/hermes-agent`）里已经有 Hermes、fastapi、uvicorn（`/opt/hermes/.venv/bin/python`），
学伴服务直接用它跑本仓库的 `student/tutor/hermes_tutor.py`，不用在本机装 Hermes。

1. 设好密钥（只设一次，之后新开的窗口都读得到；密钥不要写进任何文件、不要发到聊天里）：
   ```powershell
   [Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "你的key", "User")
   ```
2. 开着 Docker Desktop，双击 `deploy/hermes-tutor/start-tutor.bat`：起一个叫 `kykt-tutor` 的容器，
   端口只发布到本机 `127.0.0.1:18100`，Hermes 的人设和日志放在 Docker 卷 `kykt_tutor_home` 里。
3. 工作台连过去：
   ```
   python student/workbench/workbench.py --course courses/llm-chatgpt --tutor http://127.0.0.1:18100
   ```
4. 停止：`docker stop kykt-tutor`；看日志：`docker logs kykt-tutor`。

容器里要监听 `0.0.0.0` 才能被端口转发到，所以 `hermes_tutor.py` 加了 `--host`；默认仍是 `127.0.0.1`。
