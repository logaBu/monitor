# PM2 管理指南

## 启动服务

### 首次启动
```bash
# 1. 停止当前手动运行的服务 (Ctrl+C)
# 2. 启动 pm2 管理的服务
pm2 start ecosystem.config.js

# 3. 查看状态
pm2 list

# 4. 保存配置（重启后自动恢复）
pm2 save

# 5. 设置开机自启（可选）
pm2 startup
```

## 常用命令

### 查看状态
```bash
pm2 list                    # 查看所有进程
pm2 status                  # 同上
pm2 show quant-backend      # 查看后端详情
pm2 show quant-frontend     # 查看前端详情
```

### 日志查看
```bash
pm2 logs                    # 查看所有日志
pm2 logs quant-backend      # 只看后端日志
pm2 logs quant-frontend     # 只看前端日志
pm2 logs --lines 100        # 查看最近100行
```

### 重启服务
```bash
pm2 restart all             # 重启所有
pm2 restart quant-backend   # 只重启后端
pm2 restart quant-frontend  # 只重启前端
pm2 reload all              # 平滑重启（推荐）
```

### 停止服务
```bash
pm2 stop all                # 停止所有
pm2 stop quant-backend      # 停止后端
pm2 stop quant-frontend     # 停止前端
```

### 删除进程
```bash
pm2 delete all              # 删除所有
pm2 delete quant-backend    # 删除后端
pm2 delete quant-frontend   # 删除前端
```

### 监控
```bash
pm2 monit                   # 实时监控 CPU/内存
```

## 更新配置后

如果修改了 `ecosystem.config.js`：
```bash
pm2 reload ecosystem.config.js
pm2 save
```

## 日志文件位置

- 后端日志：`./logs/backend-error.log` 和 `./logs/backend-out.log`
- 前端日志：`./logs/frontend-error.log` 和 `./logs/frontend-out.log`

## 注意事项

⚠️ **不要同时用 pm2 和 Dashboard 启动策略！**
- 策略脚本只通过 Dashboard 启动
- pm2 只管理前端和后端服务
- 通过 Dashboard 的"启动策略"按钮来控制策略运行

## 迁移步骤

从手动运行迁移到 pm2：

```bash
# 1. 停止所有手动运行的服务
# 按 Ctrl+C 停止所有终端中的 uvicorn 和 npm

# 2. 停止所有旧的策略进程（如果有）
pm2 list
pm2 delete okx_xrp_spot_bot
pm2 delete okx_doge_maker_bot
# ... 删除所有策略进程

# 3. 启动新的配置
pm2 start ecosystem.config.js
pm2 save

# 4. 访问 Dashboard
# 打开浏览器：http://localhost:5173
# 通过界面启动策略
```
