"""Builds the desktop app and a ZIP of it into dist/.  First: pip install -r requirements-desktop.txt"""
import os, shutil, sys
from importlib import metadata
from pathlib import Path
import PyInstaller.__main__

os.chdir(Path(__file__).resolve().parent)
NAME='AI Table Talk';OUT=Path('dist')/NAME
PyInstaller.__main__.run(['desktop.py','--name',NAME,'--windowed','--noconfirm','--clean','--log-level','WARN','--specpath','build',
    '--icon',str(Path('icon.ico').resolve()),'--add-data',str(Path('index.html').resolve())+os.pathsep+'.',
    *[x for m in ('setuptools','_distutils_hack','packaging') for x in ('--exclude-module',m)]])

# Windows marks downloaded files, and .NET then refuses to load the window. This file allows it for this app only.
(OUT/(NAME+'.exe.config')).write_text('<?xml version="1.0"?>\n<configuration>\n  <runtime>\n    <loadFromRemoteSources enabled="true"/>\n  </runtime>\n</configuration>\n',encoding='utf8')

# The app contains other people's work, so their licences have to come with it.
parts=[('Python '+sys.version.split()[0],(Path(sys.base_prefix)/'LICENSE.txt').read_text(encoding='utf8')),
    ('Microsoft Edge WebView2 SDK',Path('docs/WebView2-licence.txt').read_text(encoding='utf8'))]
for name in ('pywebview','pythonnet','clr_loader','cffi','pycparser','bottle','proxy_tools','typing_extensions'):
    d=metadata.distribution(name);found=[f for f in d.files or [] if '.dist-info' in str(f) and f.name.upper().startswith(('LICENSE','LICENCE','COPYING'))]
    text='\n'.join(f.locate().read_text(encoding='utf8') for f in found)
    if not text:text='Author: '+d.metadata['Author']+'\nLicence: '+d.metadata['License']+', with the same terms as in LICENSE.txt\n'
    parts.append((name+' '+d.version,text))
(OUT/'Licences of included software.txt').write_text('\n\n'.join('='*70+'\n'+name+'\n'+'='*70+'\n\n'+text.strip() for name,text in parts)+'\n',encoding='utf8')
shutil.copy('LICENSE',OUT/'LICENSE.txt');shutil.copy('START HERE.txt',OUT)
print(shutil.make_archive('dist/AI-Table-Talk-Windows','zip','dist',NAME))
