---
status: todo
phase: 11
feature: 背景 AI
needs: [329]
---
# AI 任務：待綁定 RSS Series，加送下載的閘

現在：認不出作品的 RSS 訂閱等你一個個綁定。做完：AI 先綁，一次要送出太多下載或磁碟不夠時停下來等你按。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

待綁定的 RSS Series 等人猜是哪部作品。綁定會補舊集送單，送出的 torrent 收不回，所以這張同時做背景任務的送下載閘，評估件數也照高風險的 60 件。

## Approach

1. 決定的形狀：猜作品（候選由程式先用 TMDB、Bangumi、Mikan 查好）、選 Route 後綁定，或交給人。Route 沒有預設、不只一條可選時做成 Proposal。驗證：名字、開播日、唯一性。
2. **送下載的閘**（放在地基的套用路徑上，所有帶 `Flag.DOWNLOADS` 的命令都適用，不只這一型）：這一次會送出的 torrent 超過 `AiSettings.card_downloads`（13），或送完剩餘磁碟會低於最低剩餘磁碟設定，就不送，改成 Proposal，附原因。套用前要知道會送幾個（2026-11-15 計劃審查，使用者同意）：`rss.bind_series` 現在一路做到送出（`_backfill` 讀完 Mikan 才知道有幾集，`_submit_waiting` 接著送），所以把綁定拆成「補集寫成 Item」和「送出」兩段，閘卡在中間。閘只擋背景 AI 的套用：人按的與 `system` 的綁定照舊一路送出，ADR 0007 與 brief §15 定的是綁定時一律補齊舊集、不加開關。plan 講綁定與補舊集先後的敘述（§3〈要打網路的命令先打再寫〉、§8.5）同輪改。其他帶 `Flag.DOWNLOADS` 的命令各自怎麼數，在這張定並寫進這張票的〈Notes〉。
3. 案例集：從真實的待綁定清單取樣，至少 60 件，連同標準答案凍進 repo（取樣方法與去識別化寫進這張票的〈Notes〉）。
4. 跑評估（兩種接口），達標才在設定頁放開關。
5. 文件：brief §14、plan §3.2 或 §4.5（閘寫在哪照第 05 張的結構）、`GLOSSARY.md`。

## Done when

- [ ] 背景 AI 綁錯一個 Series 時送出的 torrent 不超過 13 個，多的停在 Proposal（整合測試）
- [ ] 磁碟不夠時不送、改 Proposal（整合測試）
- [ ] Route 不只一條時停在 Proposal（整合測試）
- [ ] 真模型評估 ≥ 60 件：套用的錯 0 件、交回人的比例 ≤ 5%，數字在這張票的〈Evidence〉 與研究紀錄
- [ ] AI 關著或開關在人時行為不變（整合測試）；設定頁有開關
- [ ] 全部檢查、pytest、vitest 綠

## References

- spec〈AI 任務與 `ai_worker`〉送下載的閘、〈第一批任務型別〉、〈AI 評估〉、〈共同規則〉；brief §15〈綁定〉〈補舊集與第一輪〉、§14；plan §8.5〈自動綁定〉〈RSS Series 的鍵〉；C1 表「待綁定 RSS Series」那一列、C3 表「送單的數量與磁碟閘」；`AiSettings.card_downloads`；票 328、329

## Notes

- 舊編號：M6 票 09（`.scratch/m6/issues/09-pending-series-task.md`）
- 舊票的 Blocked by：06

## Evidence
