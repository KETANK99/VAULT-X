"""VAULT X — Cross-platform offline password manager. Compatible with OfflinePasswordSaver/vault.dat."""
import base64, ctypes, json, os, re, secrets, socket, sys, threading, time, shutil, subprocess
from pathlib import Path
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QPropertyAnimation, QEasingCurve, QRectF, QAbstractNativeEventFilter
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QLinearGradient, QFont, QAction, QIcon, QShortcut, QKeySequence
from PySide6.QtWidgets import (QStyle, QApplication, QMainWindow, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
 QLabel, QPushButton, QLineEdit, QDialog, QDialogButtonBox, QMessageBox, QTableWidget, QTableWidgetItem,
 QHeaderView, QStackedWidget, QCheckBox, QSpinBox, QComboBox, QSystemTrayIcon, QMenu, QFileDialog,
 QAbstractItemView, QGraphicsOpacityEffect, QInputDialog)
try:
 if sys.platform != 'win32':raise ImportError
 import keyboard
except ImportError:
 keyboard = None
try:
 import winreg
except ImportError:
 winreg = None

APP='VAULT X'
ICON_PATH=Path(__file__).resolve().parent/"app_icon.ico"
DIR=(Path.home()/'Library'/'Application Support' if sys.platform=='darwin' else Path(os.environ.get('APPDATA',str(Path.home())))) / 'OfflinePasswordSaver'
LOGIN_PLIST=Path.home()/'Library'/'LaunchAgents'/'com.vaultx.desktop.plist'
def launch_args():
 if getattr(sys,'frozen',False):return [sys.executable,'--background']
 return [sys.executable,str(Path(__file__).resolve()),'--background']
FILE=DIR/'vault.dat'
RUN_KEY='OfflinePasswordSaver'

class Vault:
 def __init__(self): self.key=None; self.salt=None; self.entries=[]; self.settings={}
 @staticmethod
 def derive(pw,salt):
  return base64.urlsafe_b64encode(Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(pw.encode('utf-8')))
 def create(self,pw):
  if FILE.exists(): raise FileExistsError('An existing vault is already present')
  self.salt=os.urandom(16); self.key=self.derive(pw,self.salt); self.save()
 def unlock(self,pw):
  obj=json.loads(FILE.read_text(encoding='utf-8')); salt=base64.b64decode(obj['salt']); key=self.derive(pw,salt)
  try: data=json.loads(Fernet(key).decrypt(obj['data'].encode()).decode('utf-8'))
  except InvalidToken: return False
  self.salt,self.key=salt,key
  if isinstance(data,list): self.entries=data; self.settings={}
  else: self.entries=data.get('entries',[]); self.settings=data.get('settings',{})
  return True
 def verify(self,pw): return secrets.compare_digest(self.derive(pw,self.salt),self.key)
 def save(self):
  DIR.mkdir(parents=True,exist_ok=True)
  payload=json.dumps({'entries':self.entries,'settings':self.settings})
  token=Fernet(self.key).encrypt(payload.encode('utf-8'))
  obj={'salt':base64.b64encode(self.salt).decode(),'data':token.decode()}
  temp=FILE.with_suffix('.tmp'); temp.write_text(json.dumps(obj),encoding='utf-8'); os.replace(temp,FILE)
 def backup(self,dest):
  if not FILE.exists(): raise FileNotFoundError(FILE)
  shutil.copy2(FILE,dest)

class Signals(QObject):
 show_popup=Signal(); show_main=Signal(); otp_received=Signal(str)

class Ambient(QWidget):
 """Subtle animated glassy orbs; drawn locally without remote assets."""
 def __init__(self,parent=None):
  super().__init__(parent); self.t=0; self.setAttribute(Qt.WA_TransparentForMouseEvents)
  self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(45)
 def tick(self): self.t+=.012; self.update()
 def paintEvent(self,e):
  import math
  p=QPainter(self); p.setRenderHint(QPainter.Antialiasing)
  for i,(cx,cy,r) in enumerate(((.79,.18,175),(.48,.76,130),(.93,.86,100))):
   x=self.width()*cx+math.sin(self.t+i)*24; y=self.height()*cy+math.cos(self.t*.75+i)*20
   g=QLinearGradient(x-r,y-r,x+r,y+r)
   col=QColor(107,82,246,42) if i!=1 else QColor(34,211,238,30)
   g.setColorAt(0,col); g.setColorAt(1,QColor(20,20,45,0))
   p.setPen(Qt.NoPen); p.setBrush(g); p.drawEllipse(QRectF(x-r,y-r,r*2,r*2))

CSS='''
QWidget {color:#E9EDFF; font-family:"Segoe UI";font-size:13px;}
QMainWindow,QDialog {background:#0B1020;}
QFrame#sidebar {background:#10172B;border-right:1px solid #28314D;}
QFrame#panel {background:rgba(28,37,64,215);border:1px solid #344264;border-radius:18px;}
QFrame#tile {background:rgba(32,43,75,225);border:1px solid #3B4B73;border-radius:16px;}
QLabel#muted {color:#97A4C8;}
QLabel#heading {font-size:27px;font-weight:750;}
QLabel#brand {font-size:25px;font-weight:850;color:#D8D2FF;}
QLabel#metric {font-size:28px;font-weight:800;}
QPushButton {background:#283554;border:1px solid #42547A;border-radius:11px;padding:10px 14px;font-weight:600;}
QPushButton:hover {background:#364873;border-color:#8195E9;}
QPushButton:pressed {background:#1F2A48;}
QPushButton#primary {background:#6858EB;border:1px solid #9C8FFF;color:white;}
QPushButton#primary:hover {background:#7A6AFB;}
QPushButton#nav {background:transparent;border:0;text-align:left;padding:13px 17px;color:#ACB9D8;}
QPushButton#nav:hover {background:#243250;color:white;}
QPushButton#nav[active="true"] {background:#332E68;color:#FFFFFF;border-left:3px solid #9B8CFF;}
QLineEdit,QSpinBox,QComboBox {background:#17223A;border:1px solid #405175;border-radius:10px;padding:10px;color:#F1F3FF;selection-background-color:#6858EB;}
QLineEdit:focus,QSpinBox:focus {border:1px solid #9389FF;}
QTableWidget {background:rgba(19,28,49,225);border:1px solid #354464;border-radius:12px;gridline-color:#273450;alternate-background-color:#1C2945;}
QHeaderView::section {background:#253250;color:#BFCBEB;padding:11px;border:0;}
QTableWidget::item {padding:8px;}
QTableWidget::item:selected {background:#3C3778;}
QCheckBox {spacing:9px;}
QMenu {background:#1B2743;border:1px solid #46547A;padding:7px;}
QMenu::item {padding:8px 22px;}
QMenu::item:selected {background:#4C428D;}
'''

def button(text,fn=None,primary=False):
 b=QPushButton(text); b.setCursor(Qt.PointingHandCursor)
 if primary:b.setObjectName('primary')
 if fn:b.clicked.connect(fn)
 return b

def label(text,muted=False):
 l=QLabel(str(text)); l.setObjectName('muted' if muted else ''); return l

def card():
 f=QFrame(); f.setObjectName('panel'); return f

def strength(p):
 if not p:return 0
 n=sum(bool(re.search(pattern,p)) for pattern in (r'[a-z]',r'[A-Z]',r'\d',r'[^\w]'))
 return min(100, len(p)*4+n*12)

class EntryDialog(QDialog):
 def __init__(self,parent=None,entry=None):
  super().__init__(parent); self.setWindowTitle('Login details'); self.setMinimumWidth(465)
  self.fields={}; v=QVBoxLayout(self); v.setSpacing(12)
  for key,title in [('label','Account name'),('match','Window / website matching keyword'),('user','Username / email'),('password','Password')]:
   v.addWidget(label(title,True)); w=QLineEdit(str((entry or {}).get(key,''))); self.fields[key]=w
   if key=='password':w.setEchoMode(QLineEdit.Password)
   v.addWidget(w)
  row=QHBoxLayout(); show=QCheckBox('Show password'); show.toggled.connect(lambda x:self.fields['password'].setEchoMode(QLineEdit.Normal if x else QLineEdit.Password)); row.addWidget(show)
  row.addStretch(); row.addWidget(button('Generate',self.generate)); v.addLayout(row)
  v.addWidget(label('Matching keyword is compared with the active window title.',True))
  actions=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); actions.accepted.connect(self.accept); actions.rejected.connect(self.reject); v.addWidget(actions)
 def generate(self): self.fields['password'].setText(generate_password(24,True,True))
 def accept(self):
  if not self.fields['label'].text().strip() or not self.fields['user'].text().strip():
   QMessageBox.warning(self,'Missing information','Account name and username are required.');return
  super().accept()
 def result(self):return {k:(w.text() if k=='password' else w.text().strip()) for k,w in self.fields.items()}

def generate_password(n=24,symbols=True,numbers=True):
 import string
 chars=string.ascii_letters+(string.digits if numbers else '')+('!@#$%^&*_-+=' if symbols else '')
 return ''.join(secrets.choice(chars) for _ in range(n))

def active_window():
 if sys.platform!='win32':return 0,''
 u=ctypes.windll.user32; hwnd=u.GetForegroundWindow(); n=u.GetWindowTextLengthW(hwnd)
 buf=ctypes.create_unicode_buffer(n+1); u.GetWindowTextW(hwnd,buf,n+1)
 return hwnd,buf.value

def activate_window(hwnd):
 if not hwnd or sys.platform!='win32':return False
 u=ctypes.windll.user32
 if not u.IsWindow(hwnd):return False
 if u.IsIconic(hwnd):u.ShowWindow(hwnd,9)
 u.SetForegroundWindow(hwnd)
 if u.GetForegroundWindow()==hwnd:return True
 # Windows may block SetForegroundWindow across GUI input threads.
 # Temporarily attach input queues, then always detach them.
 kernel=ctypes.windll.kernel32
 current=kernel.GetCurrentThreadId()
 foreground=u.GetForegroundWindow()
 target_thread=u.GetWindowThreadProcessId(hwnd,None)
 foreground_thread=u.GetWindowThreadProcessId(foreground,None) if foreground else 0
 attached=[]
 try:
  for thread in (foreground_thread,target_thread):
   if thread and thread!=current and thread not in attached:
    if u.AttachThreadInput(current,thread,True):attached.append(thread)
  u.BringWindowToTop(hwnd)
  u.SetForegroundWindow(hwnd)
  return u.GetForegroundWindow()==hwnd
 finally:
  for thread in reversed(attached):u.AttachThreadInput(current,thread,False)

def target_process_name(hwnd):
 """Best-effort Windows process-name lookup; never trust window titles alone."""
 if sys.platform!='win32' or not hwnd:return ''
 try:
  pid=ctypes.c_ulong()
  ctypes.windll.user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
  if not pid.value:return ''
  kernel=ctypes.windll.kernel32
  handle=kernel.OpenProcess(0x1000,False,pid.value) # PROCESS_QUERY_LIMITED_INFORMATION
  if not handle:return ''
  try:
   buf=ctypes.create_unicode_buffer(32768)
   size=ctypes.c_ulong(len(buf))
   if kernel.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)):
    return Path(buf.value).name.lower()
  finally:kernel.CloseHandle(handle)
 except Exception:pass
 return ''

# Autofill works in browsers and desktop apps, including GlobalProtect.
# This does NOT verify that the focused field is a password field.
# To avoid accidentally exposing passwords, known editors are blocked.
# Unknown process identities are blocked rather than silently trusted.

BLOCKED_AUTOFILL_PROCESSES={
 'notepad.exe','notepad++.exe','code.exe','code - insiders.exe',
 'sublime_text.exe','atom.exe','wordpad.exe','winword.exe',
 'excel.exe','powerpnt.exe','pycharm64.exe','idea64.exe',
 'devenv.exe','obsidian.exe','typora.exe','write.exe'
}
BLOCKED_AUTOFILL_TITLES=(' - notepad',' - visual studio code',' - notepad++',
 ' - sublime text',' - wordpad',' - microsoft word',' - obsidian')

class WindowsSessionLockFilter(QAbstractNativeEventFilter):
 """Handle WTS_SESSION_LOCK (0x7) from WM_WTSSESSION_CHANGE (0x02B1)."""
 def __init__(self,window):
  super().__init__();self.window=window
 def nativeEventFilter(self,event_type,message):
  if sys.platform=='win32':
   try:
    from ctypes import wintypes
    class MSG(ctypes.Structure):
     _fields_=[('hwnd',wintypes.HWND),('message',wintypes.UINT),
              ('wParam',wintypes.WPARAM),('lParam',wintypes.LPARAM),
              ('time',wintypes.DWORD),('pt',wintypes.POINT)]
    msg=MSG.from_address(int(message))
    if msg.message==0x02B1 and msg.wParam==0x7:
     if self.window.vault.settings.get('lock_on_windows_lock',True):
      QTimer.singleShot(0,self.window.lock)
   except Exception:pass
  return False,0

def otp_from_text(txt):
 m=re.search(r'(?:otp|code|pin|passcode|password)\D{0,40}?(?<!\d)(\d{4,8})(?!\d)',txt,re.I)
 if not m:m=re.search(r'(?<!\d)(\d{4,8})(?!\d)',txt)
 return m.group(1) if m else None

class OtpServer:
 def __init__(self,settings,callback):self.settings=settings;self.callback=callback;self.httpd=None;self.error=None
 def start(self):
  outer=self
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def respond(self,status,msg):
    data=msg.encode();self.send_response(status);self.send_header('Content-Type','text/plain');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
   def handle_request(self,body):
    url=urlparse(self.path)
    if url.path!='/otp':return self.respond(404,'not found')
    q=parse_qs(url.query); st=outer.settings(); provided=q.get('t',[''])[0] or self.headers.get('X-Token',''); token=st.get('otp_token','')
    if not token or not secrets.compare_digest(provided.encode(),token.encode()):return self.respond(403,'bad token')
    sender=q.get('sender',[''])[0]; msg=q.get('msg',[''])[0] or body
    flt=st.get('otp_sender','').strip().lower()
    if flt and flt not in (sender+' '+msg).lower():return self.respond(200,'ignored')
    code=otp_from_text(msg)
    if not code:return self.respond(200,'no otp found')
    outer.callback(code);self.respond(200,'ok')
   def do_GET(self):self.handle_request('')
   def do_POST(self):
    try:n=min(int(self.headers.get('Content-Length','0')),4096)
    except ValueError:return self.respond(400,'invalid length')
    self.handle_request(self.rfile.read(n).decode('utf-8','ignore'))
  try:self.httpd=ThreadingHTTPServer(('0.0.0.0',int(self.settings().get('otp_port',8765))))
  except OSError as e:self.error=str(e);return
  threading.Thread(target=self.httpd.serve_forever,daemon=True).start()
 def stop(self):
  if self.httpd:self.httpd.shutdown();self.httpd.server_close();self.httpd=None

class Window(QMainWindow):
 def __init__(self,vault):
  super().__init__()
  # Initialized before global keyboard hooks can call request_quick_popup.
  self.quick_target_lock=threading.Lock()
  self.quick_target=None
  self.quick_dialog=None
  self.vault=vault;self.signals=Signals();self.signals.show_popup.connect(self.popup);self.signals.show_main.connect(self.restore);self.signals.otp_received.connect(self.receive_otp)
  self.last_otp='';self.last_otp_time=0;self.last_activity=time.monotonic();self.locked=False;self.server=None;self.tray=None;self.hotkeys=[]
  if ICON_PATH.is_file():self.setWindowIcon(QIcon(str(ICON_PATH)))
  self.setWindowTitle('VAULT X  •  Offline Password Manager');self.resize(1170,760);self.setMinimumSize(900,600);self.setStyleSheet(CSS)
  self.make_ui();self.refresh();self.setup_tray();self.start_server();self.register_hotkeys()
  self.session_filter=WindowsSessionLockFilter(self)
  QApplication.instance().installNativeEventFilter(self.session_filter)
  self.session_notifications=False
  if sys.platform=='win32':
   try:
    hwnd=int(self.winId())
    self.session_notifications=bool(ctypes.windll.wtsapi32.WTSRegisterSessionNotification(hwnd,0))
   except Exception:pass
  self.timeout=QTimer(self);self.timeout.timeout.connect(self.check_lock);self.timeout.start(10000)
  QApplication.instance().installEventFilter(self)
 def eventFilter(self,obj,event):
  if event.type() in (2,3,4,5,6):self.last_activity=time.monotonic()
  return super().eventFilter(obj,event)
 def make_ui(self):
  base=QWidget();self.setCentralWidget(base);root=QHBoxLayout(base);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
  side=QFrame();side.setObjectName('sidebar');side.setFixedWidth(235);sv=QVBoxLayout(side);sv.setContentsMargins(15,28,15,20);sv.setSpacing(9)
  brand=label('◈  VAULT X');brand.setObjectName('brand');sv.addWidget(brand);sv.addWidget(label('PRIVATE  •  ENCRYPTED  •  OFFLINE',True));sv.addSpacing(28)
  self.nav=[]
  for text,index in [('◈   Overview',0),('▤   Password Vault',1),('✧   Generator',2),('◎   OTP Bridge',3),('⚙   Settings',4)]:
   b=button(text,lambda _,i=index:self.switch(i));b.setObjectName('nav');sv.addWidget(b);self.nav.append(b)
  sv.addStretch();sv.addWidget(label('●  Local encrypted storage',True));sv.addWidget(label('ALT+P  Quick fill',True));sv.addWidget(label('ALT+O  Fill latest OTP',True));root.addWidget(side)
  body=QWidget();root.addWidget(body,1);bv=QVBoxLayout(body);bv.setContentsMargins(26,25,26,24)
  top=QHBoxLayout();title=label('Your private space');title.setObjectName('heading');top.addWidget(title);top.addStretch();top.addWidget(button('＋  Add Login',self.add,True));top.addWidget(button('Lock',self.lock));bv.addLayout(top)
  self.stack=QStackedWidget();bv.addWidget(self.stack,1)
  self.stack.addWidget(self.overview_page());self.stack.addWidget(self.vault_page());self.stack.addWidget(self.generator_page());self.stack.addWidget(self.otp_page());self.stack.addWidget(self.settings_page());self.switch(0)
 def switch(self,i):
  self.stack.setCurrentIndex(i)
  for n,b in enumerate(self.nav):b.setProperty('active',n==i);b.style().unpolish(b);b.style().polish(b)
 def overview_page(self):
  w=QWidget();v=QVBoxLayout(w);v.setSpacing(17)
  v.addWidget(label('Everything important, protected on this device.',True))
  ambient=Ambient();ambient.setFixedHeight(72);v.addWidget(ambient)
  stats=QHBoxLayout();self.stats=[]
  for title in ('Saved logins','Weak passwords','Reused passwords'):
   f=QFrame();f.setObjectName('tile');lay=QVBoxLayout(f);lay.setContentsMargins(20,16,20,16);lay.addWidget(label(title,True));n=label('0');n.setObjectName('metric');lay.addWidget(n);stats.addWidget(f);self.stats.append(n)
  v.addLayout(stats)
  f=card();lay=QVBoxLayout(f);lay.setContentsMargins(22,22,22,22);lay.addWidget(label('Quick actions'))
  row=QHBoxLayout();row.addWidget(button('Open Vault',lambda:self.switch(1),True));row.addWidget(button('Generate Password',lambda:self.switch(2)));row.addWidget(button('Quick Autofill  Alt+P',self.popup));lay.addLayout(row)
  lay.addSpacing(14);lay.addWidget(label('Your existing vault is read and written in its original encrypted format.',True));v.addWidget(f)
  f2=card();lay2=QVBoxLayout(f2);lay2.setContentsMargins(22,22,22,22);lay2.addWidget(label('Security overview'))
  self.security=label('');self.security.setWordWrap(True);lay2.addWidget(self.security);v.addWidget(f2);v.addStretch();return w
 def vault_page(self):
  w=QWidget();v=QVBoxLayout(w);v.setSpacing(13);row=QHBoxLayout()
  self.search=QLineEdit();self.search.setPlaceholderText('Search accounts, usernames, or window keywords…');self.search.textChanged.connect(self.refresh);row.addWidget(self.search,1)
  row.addWidget(button('Edit',self.edit));row.addWidget(button('Reveal',self.reveal));row.addWidget(button('Copy ID',self.copy_user));row.addWidget(button('Copy Password',self.copy_password));row.addWidget(button('Delete',self.delete));v.addLayout(row)
  self.table=QTableWidget(0,3);self.table.setHorizontalHeaderLabels(['ACCOUNT','USERNAME','WINDOW MATCH']);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setSelectionMode(QAbstractItemView.SingleSelection);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.setAlternatingRowColors(True);self.table.doubleClicked.connect(self.edit);v.addWidget(self.table)
  v.addWidget(label('Passwords stay hidden in the table. Revealing or copying a password requires master-password confirmation.',True));return w
 def generator_page(self):
  w=QWidget();v=QVBoxLayout(w);v.setSpacing(15);v.addWidget(label('Create strong, unpredictable passwords.',True));f=card();lay=QVBoxLayout(f);lay.setContentsMargins(24,24,24,24)
  self.generated=QLineEdit();self.generated.setReadOnly(True);lay.addWidget(self.generated)
  r=QHBoxLayout();r.addWidget(label('Length'));self.length=QSpinBox();self.length.setRange(8,128);self.length.setValue(24);r.addWidget(self.length);self.numbers=QCheckBox('Numbers');self.numbers.setChecked(True);r.addWidget(self.numbers);self.symbols=QCheckBox('Symbols');self.symbols.setChecked(True);r.addWidget(self.symbols);r.addStretch();lay.addLayout(r)
  r2=QHBoxLayout();r2.addWidget(button('Generate',self.generate,True));r2.addWidget(button('Copy',lambda:self.copy_text(self.generated.text(),True)));lay.addLayout(r2);v.addWidget(f);v.addStretch();self.generate();return w
 def otp_page(self):
  w=QWidget();v=QVBoxLayout(w);v.setSpacing(15);v.addWidget(label('Receive SMS OTP codes from a phone on the same trusted Wi-Fi network.',True))
  f=card();lay=QVBoxLayout(f);lay.setContentsMargins(22,22,22,22)
  self.otp_status=label('Waiting for a code…');lay.addWidget(self.otp_status)
  self.sender=QLineEdit(self.vault.settings.get('otp_sender',''));self.sender.setPlaceholderText('Optional allowed sender / message keyword');lay.addWidget(self.sender)
  self.otp_url=QLineEdit();self.otp_url.setReadOnly(True);lay.addWidget(self.otp_url)
  r=QHBoxLayout();r.addWidget(button('Save sender',self.save_sender,True));r.addWidget(button('Copy phone URL',lambda:self.copy_text(self.otp_url.text(),False)));r.addWidget(button('Regenerate pairing token',self.rotate_token));lay.addLayout(r)
  lay.addWidget(label('Security: this HTTP bridge is local-network only, not end-to-end encrypted. Use only on trusted Wi-Fi; disable it when unnecessary.',True));v.addWidget(f);v.addStretch();return w
 def settings_page(self):
  w=QWidget();v=QVBoxLayout(w);v.setSpacing(14)
  f=card();lay=QVBoxLayout(f);lay.setContentsMargins(22,22,22,22);lay.addWidget(label('Security & Windows integration'))
  self.auto_lock_enabled=QCheckBox('Enable inactivity auto-lock')
  self.auto_lock_enabled.setChecked(bool(self.vault.settings.get('auto_lock_enabled',True)))
  lay.addWidget(self.auto_lock_enabled)
  row=QHBoxLayout();row.addWidget(label('Auto-lock after inactivity (minutes)'));self.minutes=QSpinBox();self.minutes.setRange(1,1440);self.minutes.setValue(int(self.vault.settings.get('auto_lock_minutes',10)));row.addWidget(self.minutes);row.addStretch();lay.addLayout(row)
  self.minutes.setEnabled(self.auto_lock_enabled.isChecked())
  self.auto_lock_enabled.toggled.connect(self.minutes.setEnabled)
  self.lock_on_windows_lock=QCheckBox('Lock VAULT X when Windows locks (Win + L)')
  self.lock_on_windows_lock.setChecked(bool(self.vault.settings.get('lock_on_windows_lock',True)))
  lay.addWidget(self.lock_on_windows_lock)
  if sys.platform=='darwin':
   self.lock_on_windows_lock.setEnabled(False)
   self.lock_on_windows_lock.setText('OS session lock unavailable on Mac in this build')
  lay.addWidget(label('Autofill protection: blocks known text editors; asks before filling other apps.',True))
  self.startup=QCheckBox('Start at login');self.startup.setChecked(self.autostart_enabled());lay.addWidget(self.startup)
  self.bridge=QCheckBox('Enable local phone OTP bridge');self.bridge.setChecked(bool(self.vault.settings.get('otp_enabled',False)));lay.addWidget(self.bridge)
  lay.addWidget(button('Save settings',self.save_settings,True));v.addWidget(f)
  f=card();lay=QVBoxLayout(f);lay.setContentsMargins(22,22,22,22);lay.addWidget(label('Backup & maintenance'))
  row=QHBoxLayout();row.addWidget(button('Export encrypted vault backup',self.backup));row.addWidget(button('Create desktop shortcut',self.shortcut));lay.addLayout(row)
  lay.addWidget(label('Backup contains the same encrypted vault.dat. Keep your master password; without it, the backup cannot be decrypted.',True));v.addWidget(f);v.addStretch();return w
 def refresh(self,*_):
  if not hasattr(self,'table'):return
  q=self.search.text().lower().strip();self.table.setRowCount(0);self.visible=[]
  for i,e in enumerate(self.vault.entries):
   if q and q not in ' '.join(str(e.get(k,'')) for k in ('label','user','match')).lower():continue
   row=self.table.rowCount();self.table.insertRow(row);self.visible.append(i)
   for j,k in enumerate(('label','user','match')):self.table.setItem(row,j,QTableWidgetItem(str(e.get(k,''))))
  pws=[str(e.get('password','')) for e in self.vault.entries];weak=sum(strength(p)<60 for p in pws);reused=len(pws)-len(set(pws))
  for l,n in zip(self.stats,(len(pws),weak,reused)):l.setText(str(n))
  self.security.setText(f'{weak} weak passwords and {reused} repeated password entries detected. Improve weak or reused credentials in your vault. This is a local analysis only.')
 def index(self):
  row=self.table.currentRow();return self.visible[row] if 0<=row<len(self.visible) else None
 def require_master(self):
  pw,ok=QInputDialog.getText(self,'Master password','Confirm your master password:',QLineEdit.Password)
  if not ok:return False
  if not self.vault.verify(pw):QMessageBox.warning(self,'Access denied','Incorrect master password.');return False
  return True
 def add(self):
  d=EntryDialog(self)
  if d.exec()==QDialog.Accepted:self.vault.entries.append(d.result());self.vault.save();self.refresh()
 def edit(self,*_):
  i=self.index()
  if i is None:return
  d=EntryDialog(self,self.vault.entries[i])
  if d.exec()==QDialog.Accepted:
   old=self.vault.entries[i];self.vault.entries[i]={**old,**d.result()};self.vault.save();self.refresh()
 def delete(self):
  i=self.index()
  if i is not None and QMessageBox.question(self,'Delete login','Permanently delete this saved login?')==QMessageBox.Yes:
   del self.vault.entries[i];self.vault.save();self.refresh()
 def reveal(self):
  i=self.index()
  if i is None or not self.require_master():return
  e=self.vault.entries[i];box=QMessageBox(self);box.setWindowTitle('Password reveal');box.setText(f"{e.get('label','')}\n\nUsername: {e.get('user','')}\nPassword: {e.get('password','')}");box.setStandardButtons(QMessageBox.Close);QTimer.singleShot(10000,box.close);box.exec()
 def copy_text(self,txt,secret=False):
  if not txt:return
  cb=QApplication.clipboard();cb.setText(txt)
  if secret:QTimer.singleShot(20000,lambda:cb.clear() if cb.text()==txt else None)
 def copy_user(self):
  i=self.index()
  if i is not None:self.copy_text(self.vault.entries[i].get('user',''))
 def copy_password(self):
  i=self.index()
  if i is not None and self.require_master():self.copy_text(self.vault.entries[i].get('password',''),True)
 def generate(self):self.generated.setText(generate_password(self.length.value(),self.symbols.isChecked(),self.numbers.isChecked()))
 def backup(self):
  dest,_=QFileDialog.getSaveFileName(self,'Save encrypted backup',str(Path.home()/'Desktop'/f'vault-x-{datetime.now():%Y%m%d}.dat'),'Encrypted vault (*.dat)')
  if dest:
   try:self.vault.backup(dest);QMessageBox.information(self,'Backup saved','Encrypted backup created successfully.')
   except Exception as e:QMessageBox.critical(self,'Backup failed',str(e))
 def save_sender(self):self.vault.settings['otp_sender']=self.sender.text().strip();self.vault.save()
 def rotate_token(self):
  if QMessageBox.question(self,'Rotate token','Existing phone integrations will stop working until updated. Continue?')!=QMessageBox.Yes:return
  self.vault.settings['otp_token']=secrets.token_urlsafe(24);self.vault.save();self.update_otp_url()
 def update_otp_url(self):
  sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
  try:sock.connect(('10.255.255.255',1));ip=sock.getsockname()[0]
  except OSError:ip='127.0.0.1'
  finally:sock.close()
  self.otp_url.setText(f"http://{ip}:{int(self.vault.settings.get('otp_port',8765))}/otp?t={self.vault.settings.get('otp_token','')}")
 def receive_otp(self,code):
  if code=='__FILL__':self.fill_otp();return
  if self.locked:return
  self.last_otp=code;self.last_otp_time=time.monotonic();self.otp_status.setText('Latest OTP received • '+('●'*len(code))+' • Alt+O to fill')
 def start_server(self):
  if self.server:self.server.stop();self.server=None
  if not self.vault.settings.get('otp_token'):
   self.vault.settings['otp_token']=secrets.token_urlsafe(24);self.vault.save()
  self.update_otp_url()
  if self.vault.settings.get('otp_enabled',False) and not self.locked:
   self.server=OtpServer(lambda:self.vault.settings,lambda code:self.signals.otp_received.emit(code));self.server.start()
   if self.server.error:QMessageBox.warning(self,'OTP bridge',self.server.error)
 def save_settings(self):
  self.vault.settings['auto_lock_minutes']=self.minutes.value();self.vault.settings['auto_lock_enabled']=self.auto_lock_enabled.isChecked();self.vault.settings['lock_on_windows_lock']=self.lock_on_windows_lock.isChecked();self.vault.settings['otp_enabled']=self.bridge.isChecked();self.vault.save()
  self.set_autostart(self.startup.isChecked());self.start_server();QMessageBox.information(self,'Settings','Settings saved.')
 def autostart_enabled(self):
  if sys.platform=='darwin':return LOGIN_PLIST.exists()
  if not winreg:return False
  try:
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as k:winreg.QueryValueEx(k,RUN_KEY);return True
  except OSError:return False
 def set_autostart(self,enabled):
  if sys.platform=='darwin':
   import plistlib
   try:
    if enabled:
     LOGIN_PLIST.parent.mkdir(parents=True,exist_ok=True)
     LOGIN_PLIST.write_bytes(plistlib.dumps({'Label':'com.vaultx.desktop','ProgramArguments':launch_args(),'RunAtLoad':True}))
    else:LOGIN_PLIST.unlink(missing_ok=True)
   except OSError as e:QMessageBox.warning(self,'Startup',str(e))
   return
  if not winreg:return
  try:
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run',0,winreg.KEY_SET_VALUE) as k:
    if enabled:winreg.SetValueEx(k,RUN_KEY,0,winreg.REG_SZ,subprocess.list2cmdline(launch_args()))
    else:
     try:winreg.DeleteValue(k,RUN_KEY)
     except FileNotFoundError:pass
  except OSError as e:QMessageBox.warning(self,'Startup',str(e))
 def shortcut(self):
  """Create and verify a .lnk on the actual Windows Desktop (including OneDrive)."""
  if sys.platform!='win32':
   QMessageBox.information(self,'Shortcut','Drag VAULT X from Applications to the Dock.');return
  try:
   script=Path(__file__).resolve()
   exe=Path(sys.executable).resolve()
   gui_exe=exe.with_name('pythonw.exe')
   if not getattr(sys,'frozen',False) and gui_exe.is_file():exe=gui_exe
   def ps(value):return "'"+str(value).replace("'","''")+"'"
   quoted_script = ps('' if getattr(sys,'frozen',False) else chr(34) + str(script) + chr(34))
   command=(
    "$ErrorActionPreference='Stop';"
    "$desktop=[Environment]::GetFolderPath('DesktopDirectory');"
    "if (-not $desktop -or -not (Test-Path -LiteralPath $desktop)) { throw 'Desktop directory unavailable' };"
    "$path=Join-Path $desktop 'VAULT X.lnk';"
    "$shell=New-Object -ComObject WScript.Shell;"
    "$link=$shell.CreateShortcut($path);"
    f"$link.TargetPath={ps(exe)};"
    f"$link.Arguments={quoted_script};"
    f"$link.WorkingDirectory={ps(script.parent)};"
    "$link.Description='VAULT X Password Manager';"
    f"$link.IconLocation={ps(str(ICON_PATH) + ',0' if ICON_PATH.is_file() else exe)};"
    "$link.Save();"
    "if (-not (Test-Path -LiteralPath $path)) { throw 'Shortcut not created' };"
    "Write-Output $path"
   )
   flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
   result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
                         check=True,capture_output=True,text=True,creationflags=flags)
   location=result.stdout.strip().splitlines()[-1]
   QMessageBox.information(self,'Shortcut created',f'VAULT X shortcut created at:\n{location}')
  except Exception as e:
   details=e.stderr.strip() if isinstance(e,subprocess.CalledProcessError) and e.stderr else str(e)
   QMessageBox.critical(self,'Shortcut failed',f'Could not create Desktop shortcut:\n{details}')
 def setup_tray(self):
  self.tray=QSystemTrayIcon(self)
  pix=QIcon(str(ICON_PATH)) if ICON_PATH.is_file() else QIcon()
  if pix.isNull():pix=self.style().standardIcon(QStyle.StandardPixmap.SP_DialogApplyButton)
  self.tray.setIcon(pix)
  menu=QMenu()
  menu.addAction('Open VAULT X',self.restore)
  menu.addAction('Quick autofill',self.popup)
  menu.addAction('Lock vault',self.lock)
  menu.addSeparator()
  menu.addAction('Exit',self.exit_app)
  self.tray.setContextMenu(menu)
  self.tray.activated.connect(lambda reason:self.restore() if reason==QSystemTrayIcon.DoubleClick else None)
  self.tray.show()
 def register_hotkeys(self):
  if sys.platform=='darwin':return
  if not keyboard:
   QMessageBox.warning(self,'Global hotkeys unavailable','Install the keyboard package: python -m pip install keyboard')
   return
  try:
   keyboard.add_hotkey('alt+p',self.request_quick_popup,suppress=False)
   keyboard.add_hotkey('alt+o',lambda:self.signals.otp_received.emit('__FILL__'),suppress=False)
  except Exception as e:QMessageBox.warning(self,'Hotkeys',f'Global hotkeys unavailable: {e}')
 def request_quick_popup(self):
  # This runs on the keyboard hook thread, BEFORE Qt shows or focuses its dialog.
  # Saving the HWND here avoids accidentally capturing VAULT X itself.
  target=active_window()
  with self.quick_target_lock:self.quick_target=target
  self.signals.show_popup.emit()
 def popup(self):
  if sys.platform=='darwin':
   QMessageBox.information(self,'Quick Autofill','Global autofill is not available on Mac in this build. Use the vault to copy credentials manually.');return
  if self.locked:self.restore();return
  if getattr(self,'quick_dialog',None) is not None:
   d=self.quick_dialog
   d.show();d.raise_();d.activateWindow()
   d.account_table.setFocus(Qt.ShortcutFocusReason)
   return
  with self.quick_target_lock:
   saved=self.quick_target
   self.quick_target=None
  hwnd,title=saved if saved else active_window()
  if not self.vault.entries:
   QMessageBox.information(self,'Quick Autofill','No saved accounts found.')
   return
  process=target_process_name(hwnd)
  # Open selector everywhere, but refuse known editors and unknown processes.
  eligible=(bool(hwnd) and bool(process)
            and process not in BLOCKED_AUTOFILL_PROCESSES
            and not any(x in title.lower() for x in BLOCKED_AUTOFILL_TITLES))
  owner=self
  class QuickDialog(QDialog):
   def keyPressEvent(self,event):
    if event.key() in (Qt.Key_Return,Qt.Key_Enter):
     self.fill_action();event.accept();return
    if event.key()==Qt.Key_Escape:self.reject();event.accept();return
    super().keyPressEvent(event)
  class AccountTable(QTableWidget):
   def keyPressEvent(self,event):
    if event.key() in (Qt.Key_Return,Qt.Key_Enter):
     self.window().fill_action();event.accept();return
    super().keyPressEvent(event)
  d=QuickDialog(None)
  self.quick_dialog=d
  d.setWindowTitle('Quick Autofill  •  VAULT X')
  if ICON_PATH.is_file():d.setWindowIcon(QIcon(str(ICON_PATH)))
  d.resize(560,420);d.setStyleSheet(CSS)
  d.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint)
  v=QVBoxLayout(d)
  v.addWidget(label('↑ / ↓  Select account     •     Enter  Fill     •     Esc  Close',True))
  v.addWidget(label('Target: '+(title[:65] or 'Unknown window'),True))
  if not eligible:
   v.addWidget(label('Autofill blocked: text editor or unrecognized destination. No password will be typed.',True))
  table=AccountTable(0,2)
  d.account_table=table
  table.setHorizontalHeaderLabels(['ACCOUNT','USERNAME'])
  table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
  table.setSelectionBehavior(QAbstractItemView.SelectRows)
  table.setSelectionMode(QAbstractItemView.SingleSelection)
  table.setEditTriggers(QAbstractItemView.NoEditTriggers)
  table.setFocusPolicy(Qt.StrongFocus)
  v.addWidget(table)
  ids=[]
  order=sorted(range(len(self.vault.entries)),key=lambda i:0 if self.vault.entries[i].get('match') and self.vault.entries[i]['match'].lower() in title.lower() else 1)
  for i in order:
   e=self.vault.entries[i]
   r=table.rowCount();table.insertRow(r);ids.append(i)
   for j,k in enumerate(('label','user')):table.setItem(r,j,QTableWidgetItem(str(e.get(k,''))))
  if ids:table.setCurrentCell(0,0);table.selectRow(0)
  filling=[False]
  def fill(mode='both'):
   if filling[0]:return
   r=table.currentRow()
   if r<0 or r>=len(ids):return
   # Never send a password to unverified destinations.
   if not eligible:
    d.reject()
    if self.tray and self.tray.isVisible():
     self.tray.showMessage('VAULT X — Autofill blocked', 'Passwords cannot be filled into this destination.', QSystemTrayIcon.Warning, 3500)
    return
   filling[0]=True
   entry=self.vault.entries[ids[r]].copy()
   d.accept()
   def write(attempt=0):
    # The modal dialog has closed. Re-activate the ORIGINAL target window,
    # and only type when Windows confirms it is foreground.
    if not activate_window(hwnd):
     if attempt<5:
      QTimer.singleShot(140,lambda:write(attempt+1))
     else:
      QMessageBox.warning(owner,'Autofill','Could not restore the original window. Click its username field and try Alt+P again.')
     return
    # Recheck destination immediately before typing; block if process changed.
    current_process=target_process_name(hwnd)
    if not current_process or current_process!=process or current_process in BLOCKED_AUTOFILL_PROCESSES:
     return
    if not keyboard:
     QMessageBox.warning(owner,'Autofill','The keyboard package is not installed.');return
    try:
     for key in ('alt','ctrl','shift'):keyboard.release(key)
     if mode in ('both','user'):keyboard.write(str(entry.get('user','')),delay=0.003)
     if mode=='both':
      keyboard.send('tab')
      time.sleep(0.07)
     if mode in ('both','password'):keyboard.write(str(entry.get('password','')),delay=0.003)
    except Exception as e:QMessageBox.warning(owner,'Autofill failed',str(e))
   QTimer.singleShot(200,write)
  d.fill_action=lambda:fill('both')
  # QShortcut catches Return even if focus moves from the account table.
  enter_shortcut=QShortcut(QKeySequence(Qt.Key_Return),d)
  enter_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
  enter_shortcut.activated.connect(d.fill_action)
  keypad_enter_shortcut=QShortcut(QKeySequence(Qt.Key_Enter),d)
  keypad_enter_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
  keypad_enter_shortcut.activated.connect(d.fill_action)
  row=QHBoxLayout()
  row.addWidget(button('Fill ID + Password',lambda:fill('both'),True))
  row.addWidget(button('ID only',lambda:fill('user')))
  row.addWidget(button('Password only',lambda:fill('password')))
  v.addLayout(row)
  table.doubleClicked.connect(lambda _:fill('both'))
  def focus_popup():
   d.show();d.raise_();d.activateWindow()
   try:
    user32=ctypes.windll.user32
    user32.ShowWindow(int(d.winId()),5)
    user32.SetWindowPos(int(d.winId()),-1,0,0,0,0,0x0001|0x0002|0x0040)
    user32.SetForegroundWindow(int(d.winId()))
   except Exception:pass
   table.setFocus(Qt.ActiveWindowFocusReason)
  QTimer.singleShot(0,focus_popup)
  try:d.exec()
  finally:self.quick_dialog=None
 def fill_otp(self):
  if self.locked or not self.last_otp or time.monotonic()-self.last_otp_time>180:return
  if keyboard:
   try:keyboard.write(self.last_otp)
   except Exception:pass
 def check_lock(self):
  if not self.locked and self.vault.settings.get('auto_lock_enabled',True) and time.monotonic()-self.last_activity>=int(self.vault.settings.get('auto_lock_minutes',10))*60:self.lock()
 def lock(self):
  if self.locked:return
  self.locked=True;self.last_otp='';self.last_otp_time=0
  if self.server:self.server.stop();self.server=None
  self.vault.key=None;self.vault.entries=[];self.vault.settings={};self.hide()
  self.restore()
 def restore(self):
  if self.locked:
   pw,ok=QInputDialog.getText(None,'VAULT X • Unlock','Master password:',QLineEdit.Password)
   if not ok:return
   try:good=self.vault.unlock(pw)
   except Exception:good=False
   if not good:QMessageBox.warning(None,'Unlock failed','Wrong master password or damaged vault.');return
   self.locked=False;self.last_activity=time.monotonic();self.sender.setText(self.vault.settings.get('otp_sender',''));self.minutes.setValue(int(self.vault.settings.get('auto_lock_minutes',10)));self.auto_lock_enabled.setChecked(bool(self.vault.settings.get('auto_lock_enabled',True)));self.lock_on_windows_lock.setChecked(bool(self.vault.settings.get('lock_on_windows_lock',True)));self.bridge.setChecked(bool(self.vault.settings.get('otp_enabled',False)));self.start_server();self.refresh()
  self.showNormal();self.raise_();self.activateWindow()
 def closeEvent(self,event):
  if self.tray and self.tray.isVisible():event.ignore();self.hide()
  else:super().closeEvent(event)
 def exit_app(self):
  if self.session_notifications:
   try:ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(int(self.winId()))
   except Exception:pass
  if self.server:self.server.stop()
  if keyboard:
   try:keyboard.unhook_all_hotkeys()
   except Exception:pass
  QApplication.quit()

def unlock_flow():
 if sys.platform not in ('win32','darwin'):raise RuntimeError('Unsupported platform.')
 app=QApplication(sys.argv);app.setStyle('Fusion');app.setQuitOnLastWindowClosed(False)
 v=Vault()
 if FILE.exists():
  for _ in range(3):
   pw,ok=QInputDialog.getText(None,'VAULT X • Unlock','Enter master password:',QLineEdit.Password)
   if not ok:return 0
   try:good=v.unlock(pw)
   except Exception as e:QMessageBox.critical(None,'Vault error',f'Unable to read vault: {e}');return 1
   if good:break
   QMessageBox.warning(None,'Incorrect password','Try again.')
  else:return 1
 else:
  QMessageBox.information(None,'Welcome to VAULT X','Create a master password. It cannot be recovered if forgotten.')
  while True:
   pw,ok=QInputDialog.getText(None,'Create vault','Choose a master password (12+ characters recommended):',QLineEdit.Password)
   if not ok:return 0
   if len(pw)<6:QMessageBox.warning(None,'Too short','Use at least 6 characters.');continue
   again,ok=QInputDialog.getText(None,'Confirm password','Repeat your master password:',QLineEdit.Password)
   if not ok:return 0
   if pw!=again:QMessageBox.warning(None,'Mismatch','Passwords do not match.');continue
   v.create(pw);break
 win=Window(v)
 if '--background' not in sys.argv:win.show()
 return app.exec()

if __name__=='__main__':sys.exit(unlock_flow())
