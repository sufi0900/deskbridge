import uvicorn
from companion.app import create_app
if __name__=='__main__':
    uvicorn.run(create_app(),host='127.0.0.1',port=8765,proxy_headers=False,ws_max_size=4096,access_log=False)
