# 安裝與部署

## 本機預覽

1. 完整解壓縮 ZIP，在 `hakodate-guide` 開啟終端機。
2. 確認 Node.js 版本為 22 或更新版本，執行 `npm run check` 及 `npm start`。
3. 開啟 [http://127.0.0.1:5174/](http://127.0.0.1:5174/)。也可在 Windows 雙擊 `啟動網站.cmd`，並保留命令視窗。

## GitHub Pages

1. 將專案資料夾內的內容推送至 GitHub 儲存庫根目錄的 `main` 分支，包含 `.github/workflows/pages.yml` 與 `.nojekyll`。
2. 在儲存庫的 **Settings → Pages** 將 **Source** 設為 **GitHub Actions**。
3. 推送到 `main`，或從 **Actions** 手動執行「部署函館全市導覽至 GitHub Pages」。流程會先驗證資料，再部署靜態網站。

網站採相對路徑，可部署到 GitHub Pages 的專案子目錄。 [GitHub 官方部署說明](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

## 選用：重新擷取地圖圖資

請在專案根目錄執行下列指令，並以實際擷取日取代 YYYY-MM-DD。

```bash
node scripts/fetch_hakodate_map.mjs
python -B scripts/prepare_hakodate_map.py --source-dir map-sources --date YYYY-MM-DD
npm run check
```

轉換程式會確認海岸線連續、建築與道路齊全，並保留五稜郭護城河內環。最後請在地圖上核對景點標記及全市視角。
