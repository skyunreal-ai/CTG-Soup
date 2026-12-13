# CTG 控制台（console）

原 9999 运维面板，随 CTG 一起发布，对外入口：`https://ctg.071572.xyz/console/`（旧入口 `/p-9f4k2m7q3x/` 仍可用）。

## 部署位置

- 运行目录：`/www/wwwroot/panel9999`
- 服务：`ctg-panel.service`（uvicorn 监听 9999，自签 TLS，由 nginx 反代）
- 依赖：`venv/` 独立虚拟环境，见 `requirements.txt`

## 从 GitHub 更新

控制台内「更新」标签读取本仓库最新 Release：

- `GET /api/update/check`：比较 `console/VERSION` 与 Release tag
- `POST /api/update/apply`：下载 Release 源码包，取出 `console/`，备份现有 `app.py`、`static/` 到 `backups/`，覆盖后重启 `ctg-panel`

发布新版本时必须保留 `console/` 目录，否则控制台更新会安全失败并保留原文件。

## nginx

```nginx
location = /console { return 301 /console/; }
location ^~ /console/ {
    proxy_pass https://127.0.0.1:9999/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_ssl_verify off;
}
```
