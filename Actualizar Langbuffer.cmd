@echo off
rem Actualiza esta copia local de Langbuffer desde GitHub (origin/main).
rem Seguro: solo avanza si no hay cambios locales en archivos versionados
rem y si la historia local no se separo de GitHub (git pull --ff-only).
rem No toca runtime\, data\, docs\, outputs\, dist\ ni AGENTS.md (estan en .gitignore).
rem Uso: doble clic, o "Actualizar Langbuffer.cmd /nopause" desde una consola.
setlocal
rem git pull puede reescribir este mismo archivo mientras cmd lo lee:
rem por eso se ejecuta una copia temporal y se le pasa la carpeta del repo.
if /i not "%~2"=="__copia" (
  copy /y "%~f0" "%TEMP%\langbuffer-actualizar.cmd" >nul
  call "%TEMP%\langbuffer-actualizar.cmd" "%~1" __copia "%~dp0"
  exit /b
)
cd /d "%~3"
set "RC=0"

where git >nul 2>&1 || (echo [ERROR] No se encontro git en el PATH. Instala Git para Windows. & set "RC=1" & goto end)
git rev-parse --is-inside-work-tree >nul 2>&1 || (echo [ERROR] Esta carpeta no es un repositorio git. & set "RC=1" & goto end)

for /f "delims=" %%B in ('git rev-parse --abbrev-ref HEAD') do set "BRANCH=%%B"
echo Rama actual: %BRANCH%
git rev-parse --abbrev-ref @{u} >nul 2>&1 || (echo [ERROR] La rama %BRANCH% no sigue ninguna rama de GitHub. & set "RC=1" & goto end)
if /i not "%BRANCH%"=="main" echo [AVISO] No estas en main. Se actualiza la rama %BRANCH% desde su remoto.

echo.
echo Buscando novedades en GitHub...
git fetch --prune origin || (echo [ERROR] No se pudo conectar con GitHub. & set "RC=1" & goto end)

git diff --quiet && git diff --cached --quiet
if errorlevel 1 (
  echo.
  echo [ALTO] Hay cambios locales sin commitear en archivos del repositorio:
  git status --short --untracked-files=no
  echo.
  echo No se actualizo nada. Commitealos, o guardalos con "git stash", y volve a ejecutar.
  set "RC=2"
  goto end
)

for /f %%N in ('git rev-list --count HEAD..@{u}') do set "BEHIND=%%N"
for /f %%N in ('git rev-list --count @{u}..HEAD') do set "AHEAD=%%N"
if "%BEHIND%"=="0" (
  echo Ya estas al dia con GitHub.
  if not "%AHEAD%"=="0" echo [INFO] Tenes %AHEAD% commit^(s^) local^(es^) sin subir. Usa "git push" si queres publicarlos.
  goto end
)

echo.
echo Commits nuevos en GitHub: %BEHIND%
git log --oneline HEAD..@{u}
echo.
git pull --ff-only || (
  echo [ALTO] Tu copia local y GitHub tienen historias distintas. No se modifico nada.
  echo Pedile a Claude que lo revise antes de seguir.
  set "RC=3"
  goto end
)
echo.
echo Listo. Langbuffer quedo actualizado. Si la app estaba abierta, reiniciala.

:end
echo.
if /i not "%~1"=="/nopause" pause
exit /b %RC%
