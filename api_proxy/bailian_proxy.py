#!/usr/bin/env python3
"""
Bailian Coding Plan API 代理服务

将 OpenAI 兼容格式的请求转发到 Bailian Coding Plan API
运行在 localhost:8080
"""

import os
import json
import http.server
import socketserver
import urllib.request
import urllib.error
from pathlib import Path

BAILIAN_API_URL = "https://coding.dashscope.aliyuncs.com/v1/chat/completions"

CONFIG_FILE = Path(__file__).parent / "config.json"


def load_config():
    # 先尝试从.env文件加载
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith('BAILIAN_API_KEY='):
                    key = line.split('=', 1)[1]
                    if key and key != 'your-api-key-here':
                        os.environ['BAILIAN_API_KEY'] = key
    
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    return {"api_key": "", "model": "qwen3.5-plus"}


def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)


class ProxyHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")

    def send_json_response(self, status_code, data):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()

    def do_GET(self):
        if self.path == '/health':
            config = load_config()
            if config.get('api_key'):
                self.send_json_response(200, {
                    "status": "ok",
                    "service": "Bailian Coding Plan API Proxy",
                    "model": config.get('model', 'qwen3.5-plus')
                })
            else:
                self.send_json_response(503, {
                    "status": "error",
                    "message": "API key not configured. Please set API_KEY in config.json"
                })
        elif self.path == '/config':
            config = load_config()
            self.send_json_response(200, {
                "model": config.get('model', 'qwen3.5-plus'),
                "api_key_set": bool(config.get('api_key'))
            })
        else:
            self.send_json_response(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != '/v1/chat/completions':
            self.send_json_response(404, {"error": "Not found"})
            return

        config = load_config()
        api_key = config.get('api_key', '')
        
        if not api_key:
            self.send_json_response(503, {
                "error": "API key not configured",
                "message": "Please set API_KEY in config.json or API_KEY environment variable"
            })
            return

        try:
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)
            request_data = json.loads(body.decode('utf-8'))
            
            model = request_data.get('model', config.get('model', 'qwen3.5-plus'))
            
            if not any(img in str(request_data).lower() for img in ['image', 'base64']):
                model = config.get('model', 'qwen3.5-plus')
            
            proxy_request = {
                "model": model,
                "messages": request_data.get('messages', []),
                "max_tokens": request_data.get('max_tokens', 512),
                "stream": False
            }
            
            req = urllib.request.Request(
                BAILIAN_API_URL,
                data=json.dumps(proxy_request).encode('utf-8'),
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {api_key}',
                    'User-Agent': 'openclaw/1.0.0',
                    'Accept': 'application/json',
                    'X-Client-Name': 'openclaw',
                    'X-Client-Version': '1.0.0',
                },
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=60) as response:
                response_data = response.read().decode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(response_data.encode('utf-8'))
                
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else str(e)
            print(f"API Error [{e.code}]: {error_body}")
            self.send_json_response(e.code, {"error": error_body})
            
        except json.JSONDecodeError as e:
            self.send_json_response(400, {"error": f"Invalid JSON: {e}"})
            
        except Exception as e:
            print(f"Proxy Error: {e}")
            self.send_json_response(500, {"error": str(e)})


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Bailian Coding Plan API Proxy')
    parser.add_argument('--port', type=int, default=8080, help='Port to listen on')
    parser.add_argument('--api-key', type=str, help='Bailian API key')
    parser.add_argument('--model', type=str, default='qwen3.5-plus', help='Default model')
    args = parser.parse_args()
    
    config = load_config()
    
    if args.api_key:
        config['api_key'] = args.api_key
        print(f"API key updated from command line")
    
    if args.model:
        config['model'] = args.model
    
    env_api_key = os.environ.get('BAILIAN_API_KEY') or os.environ.get('DASHSCOPE_API_KEY')
    if env_api_key and not config.get('api_key'):
        config['api_key'] = env_api_key
        print("API key loaded from environment variable")
    
    save_config(config)
    
    if not config.get('api_key'):
        print("\n" + "=" * 50)
        print("WARNING: API key not configured!")
        print("=" * 50)
        print("Please set API key using one of these methods:")
        print("  1. Edit config.json: api_proxy/config.json")
        print("  2. Command line: --api-key YOUR_API_KEY")
        print("  3. Environment: BAILIAN_API_KEY or DASHSCOPE_API_KEY")
        print("=" * 50 + "\n")
    
    port = args.port
    with socketserver.TCPServer(("", port), ProxyHandler) as httpd:
        print(f"\nBailian API Proxy running on http://localhost:{port}")
        print(f"Model: {config.get('model', 'qwen3.5-plus')}")
        print(f"API Key: {'configured' if config.get('api_key') else 'NOT SET'}")
        print("\nEndpoints:")
        print(f"  GET  /health              - Health check")
        print(f"  GET  /config              - Show config")
        print(f"  POST /v1/chat/completions - OpenAI compatible API")
        print("\nPress Ctrl+C to stop\n")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")


if __name__ == '__main__':
    main()