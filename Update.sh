#!/usr/bin/env bash
# OTA 入口：转发到红绿发布体系的无缝更新脚本
exec bash /www/wwwroot/ctg-deploy/ota-update.sh "$@"
