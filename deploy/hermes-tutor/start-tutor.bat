@echo off
chcp 65001 >nul
rem 在 Docker 里起学伴服务（Hermes）：用 Hermes 官方镜像，跑本仓库的 student/tutor/hermes_tutor.py。
rem 端口只发布到本机 127.0.0.1:18100；密钥从环境变量 DEEPSEEK_API_KEY 传进容器，不写进任何文件。
rem 起好后工作台加 --tutor http://127.0.0.1:18100 连过去。停止：docker stop kykt-tutor
cd /d "%~dp0..\.."
if not defined DEEPSEEK_API_KEY (
  echo 没有设环境变量 DEEPSEEK_API_KEY。先在 PowerShell 里运行：
  echo   [Environment]::SetEnvironmentVariable^("DEEPSEEK_API_KEY", "你的key", "User"^)
  echo 然后关掉这个窗口、重新双击。
  pause
  exit /b 1
)
docker rm -f kykt-tutor >nul 2>nul
docker run -d --name kykt-tutor -p 127.0.0.1:18100:18100 -e DEEPSEEK_API_KEY -e PYTHONPATH=/opt/hermes -w /opt/hermes ^
  -v "%CD%\student\tutor:/tutor:ro" -v kykt_tutor_home:/tutor-home ^
  --entrypoint /opt/hermes/.venv/bin/python nousresearch/hermes-agent:latest ^
  /tutor/hermes_tutor.py --host 0.0.0.0 --port 18100 --home /tutor-home
if errorlevel 1 ( pause & exit /b 1 )
echo 等学伴服务起来……
for /l %%i in (1,1,60) do (
  curl -s -o nul -w "%%{http_code}" http://127.0.0.1:18100/health | findstr 200 >nul && goto ok
  timeout /t 2 >nul
)
echo 60 次都没连上，看日志：
docker logs --tail 40 kykt-tutor
pause
exit /b 1
:ok
echo 学伴服务好了：http://127.0.0.1:18100
