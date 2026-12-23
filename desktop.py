"""Opens AI Table Talk in its own window. studio.py alone still works in a normal browser."""
import os, subprocess, sys, threading
import webview
import sources, studio

TITLE='AI Table Talk'

def tell(text):
    if os.name=='nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,text,TITLE,0x40)
    else:print(text,file=sys.stderr)
def show_open_window():
    """The app is already running, so bring its window to the front."""
    if os.name!='nt':return False
    import ctypes
    user=ctypes.windll.user32
    user.FindWindowW.restype=ctypes.c_void_p
    handle=user.FindWindowW(None,TITLE)
    if not handle:return False
    handle=ctypes.c_void_p(handle)
    if user.IsIconic(handle):user.ShowWindow(handle,9)
    user.SetForegroundWindow(handle)
    return True
def main():
    studio.HIDDEN=getattr(subprocess,'CREATE_NO_WINDOW',0) # No black windows when an AI starts
    try:server=studio.serve()
    except OSError:
        if not show_open_window():tell('AI Table Talk could not start. Another program is using port 47831. If AI Table Talk is open in your browser, close that first.')
        return
    try:studio.load()
    except ValueError:return tell('Your saved games file is damaged, so the app stopped to protect it.\n\n'+str(studio.DB))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    webview.settings['ALLOW_DOWNLOADS']=True
    window=webview.create_window(TITLE,'http://'+studio.host,width=1280,height=860,min_size=(420,560),background_color='#131413',text_select=True,zoomable=True)
    def choose():
        folder=window.create_file_dialog(webview.FileDialog.FOLDER)
        return folder[0] if folder else ''
    sources.choose=choose
    try:webview.start(private_mode=False,storage_path=str(studio.HOME/'window'))
    finally:studio.stop_all()

if __name__=='__main__':main()
