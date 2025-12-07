module.exports = {
    apps: [
        // 后端服务
        {
            name: 'quant-backend',
            script: 'uvicorn',
            args: 'main:app --host 0.0.0.0 --port 8000',
            cwd: './backend',
            interpreter: 'python3',
            watch: false,
            autorestart: true,
            max_restarts: 10,
            min_uptime: '10s',
            error_file: './logs/backend-error.log',
            out_file: './logs/backend-out.log',
            log_date_format: 'YYYY-MM-DD HH:mm:ss',
            env: {
                PYTHONUNBUFFERED: '1'
            }
        },

        // 前端开发服务器
        {
            name: 'quant-frontend',
            script: 'npm',
            args: 'run dev',
            cwd: './',
            watch: false,
            autorestart: true,
            max_restarts: 10,
            min_uptime: '10s',
            error_file: './logs/frontend-error.log',
            out_file: './logs/frontend-out.log',
            log_date_format: 'YYYY-MM-DD HH:mm:ss'
        }
    ]
};
