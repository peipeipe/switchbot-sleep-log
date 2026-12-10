# switchbot-sleep-log

寝室の温度・湿度・CO2 を定期記録し、COROS の睡眠スコアとの関係を見るためのプライベートリポジトリ。

## 仕組み

- `switchbot.py` が SwitchBot OpenAPI v1.1 で温度を持つデバイス（温湿度計・CO2計など）の現在値を読み、`data/sensors.csv` に追記する
- GitHub Actions の `schedule` は遅延・ドロップが多いため、外部 cron（cron-job.org）から `workflow_dispatch` API を叩いて起動する。`schedule` はバックアップ
- 認証情報は GitHub Secrets（`SWITCHBOT_TOKEN` / `SWITCHBOT_SECRET`）にのみ置く。コードや CSV には含めない

## セットアップ（手作業）

1. SwitchBot アプリ → プロフィール → 設定 → アプリバージョンを10回タップ → 開発者オプション でトークンとシークレットを表示
2. このリポジトリの Settings → Secrets and variables → Actions に `SWITCHBOT_TOKEN` と `SWITCHBOT_SECRET` を登録
3. GitHub の Fine-grained PAT を作成（対象はこのリポジトリのみ、Permissions は Actions: Read and Write）
4. cron-job.org でジョブを作成:
   - URL: `https://api.github.com/repos/peipeipe/switchbot-sleep-log/actions/workflows/log-sensors.yml/dispatches`
   - Method: POST
   - Headers: `Accept: application/vnd.github.v3+json` / `Authorization: Bearer <PAT>` / `Content-Type: application/json`
   - Body: `{"ref":"main"}`
   - スケジュール: 毎日 21:00〜09:00 JST、15分おき（タイムゾーン Asia/Tokyo）

## CSV の列

`timestamp_jst, device_id, device_name, device_type, temperature, humidity, co2, battery`
