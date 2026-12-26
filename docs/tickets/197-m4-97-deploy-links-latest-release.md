---
status: done
phase: 6
feature: 部署與發版
---
# 部署檔改用固定網址：README 指「最新 Release」的附件，發版不必再改連結

README 兩份與 `requirements.md` 的部署檔連結寫死版號（`raw.githubusercontent.com/1morr/Berth/v0.2.4/deploy/...`），每次發版都要改。忘了改有 `test_readme_docs.py` 擋，但仍是每版一次的手工。使用者（2026-10-13）要固定網址。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

README 兩份與 `requirements.md` 的部署檔連結寫死版號（`raw.githubusercontent.com/1morr/Berth/v0.2.4/deploy/...`），每次發版都要改。忘了改有 `test_readme_docs.py` 擋，但仍是每版一次的手工。使用者（2026-10-13）要固定網址。

採用 Immich 的慣例：它的安裝說明寫 `wget https://github.com/immich-app/immich/releases/latest/download/docker-compose.yml` 與 `example.env`。`releases/latest/download/<檔名>` 永遠轉到最新正式版的附件，預發佈不算「最新」。連結指 release 而不是 `main`，所以照樣不會讓 compose 比 image 新。

這推翻票 71 的「Release 頁只放說明、不附檔案」。使用者先前在意的是 zip，兩個純文字附件不在此限。

## Approach

1. `release.yml` 建 Release 時附兩個檔：`deploy/docker-compose.yml` 以 `docker-compose.yml` 上傳，`deploy/.env.example` 以 `example.env` 上傳。GitHub 會改名開頭是 `.` 的附件，開工時先查證這一點（REST API「Upload a release asset」的說明），把結論與來源補進 brief §20。
2. README 兩份、`requirements.md` 的連結改成 `https://github.com/1morr/Berth/releases/latest/download/docker-compose.yml` 與 `.../example.env`，`curl` 那兩行也是。說明裡「這一版的副本」的措辭跟著改。
3. `upgrading.md`：要固定某一版的人，把 `latest/download` 換成 `download/v<版號>`，照這個寫法說明。
4. Unraid 那段原本叫人打開連結、複製貼上。附件點下去是下載，要改成「下載後打開，全選複製貼上」之類的說法，實際走一次確認可行。
5. `test_readme_docs.py`：
   - 改守「部署檔連結一律是 `releases/latest/download/` 加上那兩個檔名」。
   - 另守「`release.yml` 上傳的正是這兩個檔、這兩個名字」。
   - 照全域規則，在測試檔內做雙向變異驗證。
6. `development.md`〈發版〉拿掉「換連結」那一步，改寫發完要確認 Release 頁有兩個附件，以及 `latest/download` 拿得到。
7. **已發布的 v0.2.4 補上附件**：`gh release upload v0.2.4`，上傳 v0.2.4 tag 底下的那兩個檔，名字照上面。這樣合併之後新連結馬上有效，不必等下一版。上傳前確認檔案取自 tag，不是 main。

## Done when

- [x] 合併後，匿名 `curl -fsSL` 新的兩個連結拿得到 v0.2.4 的那兩個檔，內容與 tag 底下的相同，貼輸出
- [x] `test_readme_docs.py` 的新規則有雙向變異驗證；README 兩份標題層級與連結仍一致
- [x] brief §20 補上附件命名的查證結果（附來源）；development.md、upgrading.md、requirements.md、CHANGELOG 同步；progress.md「偏差與決定」記一行（推翻票 71）
- [x] 全部檢查、pytest 綠

## References

- `docs/development.md`〈發版〉；`.github/workflows/release.yml`；`tests/unit/test_readme_docs.py`；`docs/guide/upgrading.md`、`docs/guide/requirements.md`〈Unraid〉；M4 票 71（「Release 頁不附檔案」的由來）

## Evidence

舊流程在 `35223b90`（2026-10-13）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 驗收 1（2026-10-13，v0.2.4 補上附件之後；README 還沒合併也不影響這兩條連結）：

  ```
  $ curl -fsSLo docker-compose.yml https://github.com/1morr/Berth/releases/latest/download/docker-compose.yml
  $ curl -fsSLo .env https://github.com/1morr/Berth/releases/latest/download/example.env
  $ git show v0.2.4:deploy/docker-compose.yml | cmp - docker-compose.yml && echo same
  same
  $ git show v0.2.4:deploy/.env.example | cmp - .env && echo same
  same
  ```

  `latest/download/example.env` 302 到 `releases/download/v0.2.4/example.env`，最後 `Content-Disposition: attachment;
  filename=example.env`；playwright 點兩條連結都觸發下載、檔名正確、內容是純文字。在 Unraid Compose Manager 裡貼上那一半
  沒有實跑（手邊沒有 Unraid），`requirements.md` 段首的「paste-in steps came after that test」照舊成立。
- code-review 未處理（Standards 軸的判斷題）：`deploy_link_violations` 比對大小寫敏感（`1morr/berth` 會溜過）；
  `release_assets` 不檢查 `cp` 在 `gh` 之前、`mkdir assets` 也不檢查，指令用 `\` 跨行會誤紅（安全方向）；
  `missing_deploy_links` 把程式碼區塊裡的 `curl` 也算有連到（與舊版相同）。附件名與 Immich 理由寫在六處，
  只有測試與 workflow 兩處有閘門。

## 舊流程的資料

- 舊編號：M4 票 97（`.scratch/m4/issues/97-deploy-links-latest-release.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-13 | M4 97 部署檔改用固定網址：最新 Release 的附件 | `release.yml` 先把 `deploy/docker-compose.yml`、`deploy/.env.example` `cp` 成 `assets/docker-compose.yml`、`assets/example.env`（GitHub 會改掉開頭是 `.` 的附件名，brief §20.17 補查證），`gh release create` 附上、重跑走 `upload --clobber`。README 兩份、`requirements.md`〈Unraid〉（改成先下載再全選貼上）連 `releases/latest/download/<附件名>`；`upgrading.md` 說明換成 `download/v<版號>` 固定一版；development.md〈發版〉拿掉換連結、改成發完確認附件；compose 開頭註解改 `cp example.env .env`。`test_readme_docs.py`：連結規則與 workflow 附件規則（shlex 拆 `cp` / `gh`，沒有 `--clobber` 的 upload 不算）各有紅綠雙向變異。**v0.2.4 已補附件**（使用者同意後 `gh release upload`，檔案取自 tag `e8a45c4`）：匿名 `curl -fsSL` 兩條新連結與 `git show v0.2.4:deploy/...` `cmp` 相同，`Content-Disposition: attachment`，playwright 點連結得到下載。全部檢查綠、pytest 3872 passed / 24 deselected | 下一張 M4 票（新 session） |

### 這張票的決定與偏差

- 2026-10-13 M4 票 97：**推翻票 71 的「Release 頁只放說明、不附檔案」**：每一版附 `docker-compose.yml` 與 `example.env`，README 連 `releases/latest/download/`（Immich 的慣例，brief §19 同日那一列）。票 71 在意的是 zip，兩個純文字附件不在此限。
- 2026-10-13 M4 票 97：**`deploy/docker-compose.yml` 開頭註解改成 `cp example.env .env`**（票面沒列）：從 Release 拿到的是 `example.env`；`upgrading.md` 另說明 0.2.4 之前的版本沒有附件、改從 tag 取檔。
