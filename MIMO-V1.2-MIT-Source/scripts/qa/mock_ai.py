from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import json
calls=[];proxy=0
class Handler(BaseHTTPRequestHandler):
 def do_POST(self):
  global proxy
  payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));calls.append(payload)
  task=payload['messages'][-1]['content']
  if 'PROXY_DECISION' in task:
   proxy+=1
   result=[json.dumps({'action':'confirm','text':'需要你确认具体完成时间'},ensure_ascii=False),json.dumps({'action':'wait','text':''}),'bad json',json.dumps({'action':'speak','text':'材料已收到，我来概括当前讨论的重点。'},ensure_ascii=False)][min(proxy-1,3)]
  else:
   assert '材'*1000 in task
   result='材料重点：明确会议目标。待确认问题：完成时间。'
  data=json.dumps({'choices':[{'message':{'content':result}}]},ensure_ascii=False).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  Path('work/fixes-v1.1/mock-results.json').write_text(json.dumps({'calls':len(calls),'proxy_calls':proxy,'materials_1000_sent':True}),encoding='utf-8')
 def log_message(self,*args):pass
HTTPServer(('127.0.0.1',26781),Handler).serve_forever()
