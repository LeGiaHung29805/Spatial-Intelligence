# Moi truong phat trien

Du an dung chung moi truong Python 3.13 da cai san tai `E:\NCKH\GuardBaXat\Spatial-Intelligence\.venv`.

## Cai dat

```powershell
.\scripts\setup-venv.ps1
```

Script chi kiem tra moi truong dung chung va cac thu vien cot loi. No khong tai them hoac tao ban sao thu vien.

## Tu dong kich hoat trong VS Code

`.vscode/settings.json` da chon moi truong dung chung lam Python interpreter va bat `python.terminal.activateEnvironment`. Khi mo terminal moi trong VS Code, no tu kich hoat moi truong (hien `(.venv)` o dau dong lenh).

## Chay API

```powershell
.\scripts\start-api.ps1
```

Mac dinh API chay cong 5000. Doi cong bang `-Port`, vi du `.\scripts\start-api.ps1 -Port 8000`.
