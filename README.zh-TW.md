# GameMarketLens

[English](README.md) · [简体中文](README.zh-CN.md) · **繁體中文（目前）**

以證據為基礎的遊戲市場研究，提供可查核的來源、多語言報告與已儲存的研究紀錄。

GameMarketLens 將遊戲事實、抽樣玩家回饋、專業媒體評價與價格資訊彙整成一份報告。
讀者可以追溯來源、區分觀察與分析，並了解現有證據的缺口。

[開啟 GameMarketLens](https://gamemarketlens.com/) ·
[報告使用指南](docs/guides/report-workflow.md) ·
[來源與限制](docs/product/source-support.md)

## 主要功能

- 搜尋遊戲，並在開始研究前確認具體對象。
- 閱讀包含十四個章節的報告，查看來源、涵蓋範圍與限制。
- 儲存研究，從報告庫重新開啟，無須重複模型工作。
- 閱讀同一研究的英文、簡體中文與繁體中文版本，下載附有精簡附錄及受保護的已儲存證據連結的 PDF。
  新增或重試語言版本是需要明確發起的獨立模型操作；切換已儲存版本不會呼叫模型。
- 使用選用的瀏覽器擴充功能，提交獲准的同一遊戲 Steam 頁面。
- 取得個別授予的管理員權限後，可檢查事件與費用、管理帳戶額度，以及將通知標為已讀；
  已讀操作不會改變執行或費用狀態。

介面支援 English / 简体中文 / 繁體中文，以及淺色、深色與跟隨系統主題。
報告庫日期依瀏覽器時區顯示，仍可查看底層儲存的精確 UTC 值。
報告證據與 PDF 日期保留明確的 UTC。

## 存取與證據限制

這是供作者與獲准評審者使用的**受控存取、非商業作品集專案**。
公開註冊與對任意使用者開放的研究尚未啟用。身分驗證、帳戶隔離、來源許可、服務容量
與費用控制仍然適用。目前的私人存取模式下，報告保留至使用者手動刪除；
刪除不等於安全抹除或完整關閉帳戶。

證據涵蓋不完整的報告也可能有參考價值。抽樣評論不等於具代表性的調查，引用數量不代表
真實性評分，價格也不等於銷量或營收。已串接某個資料提供者，不代表已取得不受限的
公開或商業用途許可。更廣泛的品質、人工、無障礙、復原及發布驗收仍有未完成事項，
詳見[責任與驗收範圍](docs/project/responsibilities.md)。

## 架構與部署

網站使用 React/TypeScript。Python/FastAPI 模組化單體負責身分、來源蒐集、證據、
報告產生與發布。受保護的部署透過 Auth0 登入，以 PostgreSQL 儲存依帳戶隔離的
報告、權限、帳務及復原紀錄。資料提供者與模型呼叫受有界准入控制。
讀取已儲存內容與匯出不會產生新研究。

Render 一併提供建置後的前端與 API。正常 main 分支交付先執行 GitHub Actions，
通過檢查的業務改動再由服務自動部署。線上設定由 Dashboard/API 管理；
render.yaml 僅作重建參考，不會自動套用正式環境設定。
[設定維運指南](docs/project/deployment-documentation-maintenance.md#independent-render-configuration--current)
記錄獨立設定管理邊界與驗證依據。
[執行基線](docs/project/runtime-baseline.md)維護正式環境已採用的事實；
[架構文件](docs/architecture/overview.md)提供程式碼導覽。

## 從這裡開始

下列詳細文件目前為英文。

| 你想要…… | 閱讀入口 |
| --- | --- |
| 使用與理解報告 | [報告使用指南](docs/guides/report-workflow.md)、[來源支援](docs/product/source-support.md)、[範例](docs/guides/samples-and-screenshots.md) |
| 本機開發 | 下方快速開始及[本機開發指南](docs/guides/local-development.md) |
| 尋找功能對應的程式碼與測試 | [架構與功能導覽](docs/architecture/overview.md) |
| 維護或繼續開發 | [AGENTS](AGENTS.md)、[目前交接](PROJECT_HANDOFF.md)、[文件索引](docs/README.md) |
| 維運或復原保留資料 | [維運](docs/operations/README.md)、[資料保管](docs/project/custody.md)、[本機資料維護](docs/guides/legacy/README.md) |
| 查看某次決策或發布 | [歷史紀錄](docs/history/milestone_history.md)；既有 [v0.9 發布](https://github.com/Josh-Gamer/gamemarketlens/releases/tag/v0.9-provider-neutral-game-research)仍保留其原有證據範圍 |

## 本機快速開始

支援 Python 3.12 或 3.13。backend、frontend 與 WebExtension 是並列工作區；
請在指定的工作目錄中執行命令。

人工準備全新檢出時，從儲存庫根目錄執行：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Codex 工作樹改用自動 Environment Setup。代理須遵循 [AGENTS](AGENTS.md)，
不得自行修復相依套件。

本機應用程式開發時，從 `backend/` 執行：

```powershell
.venv\Scripts\python.exe -m uvicorn game_market_intel.api.app:app --reload
```

應用程式工廠不會自動載入 `.env`。人工開發若有意使用未追蹤的本機檔案，須在
`backend/` 明確加入 `--env-file .env`。切勿提交或顯示該檔案。

另開終端，從儲存庫根目錄執行：

```powershell
cd frontend
npm ci
npm run dev
```

Vite 使用 `127.0.0.1:5173`，後端預設使用 `127.0.0.1:8000`。

開發、離線驗證與歷史本機資料維護，請參閱[開發文件（英文）](docs/guides/local-development.md)。
