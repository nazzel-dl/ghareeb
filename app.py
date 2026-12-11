#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
غريب — افحص صورة اللي بيكلمك
=============================
بترفع صورة، السيرفر بيحتفظ بيها في الذاكرة بس (مش على الديسك) تحت توكن عشوائي،
وبيتبني منها لينكات بحث عكسي عن الصورة. الصورة بتتمسح بعد ١٠ دقايق أوتوماتيك.
"""

import base64
import json
import os
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urlparse

APP_NAME = "غريب"
VERSION = "1.0"
DEFAULT_PORT = int(os.environ.get("PORT") or 8765)

TTL = 10 * 60                 # الصورة تعيش ١٠ دقايق
MAX_BYTES = 6 * 1024 * 1024   # أقصى حجم للصورة
MAX_ITEMS = 40                # أقصى عدد صور في الذاكرة في نفس الوقت
ALLOWED = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}

STORE = {}
LOCK = threading.Lock()


def put_image(raw, ctype):
    if ctype not in ALLOWED:
        return None, "الصيغة دي مش مدعومة. جرّب صورة JPG أو PNG."
    if not raw:
        return None, "الملف فاضي."
    if len(raw) > MAX_BYTES:
        return None, "الصورة كبيرة أوي. أقصى حجم ٦ ميجا."
    now = time.time()
    token = secrets.token_urlsafe(18)
    with LOCK:
        for k in [k for k, v in STORE.items() if v["exp"] <= now]:
            STORE.pop(k, None)
        if len(STORE) >= MAX_ITEMS:
            oldest = min(STORE.items(), key=lambda kv: kv[1]["exp"])[0]
            STORE.pop(oldest, None)
        STORE[token] = {"raw": raw, "type": ctype, "exp": now + TTL, "created": now}
    return token, None


def get_image(token):
    now = time.time()
    with LOCK:
        item = STORE.get(token)
        if not item:
            return None
        if item["exp"] <= now:
            STORE.pop(token, None)
            return None
        return item


def sweeper():
    while True:
        time.sleep(45)
        now = time.time()
        with LOCK:
            for k in [k for k, v in STORE.items() if v["exp"] <= now]:
                STORE.pop(k, None)


def search_links(img_url):
    q = quote(img_url, safe="")
    return [
        {"name": "Google Lens", "hint": "أشهر بحث عكسي، بيدوّر على نفس الصورة في الويب",
         "url": "https://lens.google.com/uploadbyurl?url=" + q},
        {"name": "Yandex Images", "hint": "قوي في الصور المأخوذة من بروفايلات",
         "url": "https://yandex.com/images/search?rpt=imageview&url=" + q},
    ]


PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0a0c14">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<title>غريب — افحص صورة اللي بيكلمك</title>
<style>
  *{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
  :root{--bg:#0a0c14;--card:#12141f;--card2:#0d1018;--line:#242838;--txt:#eceff7;--dim:#939bb4;
    --ind:#7c8cff;--ind2:#5b6bf0;--amber:#fbbf24}
  html,body{margin:0;padding:0;background:var(--bg);color:var(--txt);overflow-x:hidden}
  body{font-family:"Segoe UI","Noto Sans Arabic","Noto Kufi Arabic",Tahoma,Arial,sans-serif;
    min-height:100vh;padding:16px 14px 44px;
    background:radial-gradient(700px 360px at 50% -130px, rgba(124,140,255,.22), transparent 70%),
      radial-gradient(520px 320px at 0% 30%, rgba(251,191,36,.06), transparent 70%), var(--bg)}
  .wrap{max-width:640px;margin:0 auto}
  .hidden{display:none !important}
  header{text-align:center;padding:6px 0 4px}
  .mark{width:54px;height:54px;margin:0 auto 10px;border-radius:50%;display:flex;align-items:center;
    justify-content:center;background:linear-gradient(180deg,var(--ind),var(--ind2));
    box-shadow:0 14px 34px rgba(124,140,255,.3);position:relative}
  .mark svg{width:30px;height:30px;stroke:#0a0c14;fill:none;stroke-width:2}
  .mark::after{content:"";position:absolute;inset:-7px;border-radius:50%;
    border:1px solid rgba(124,140,255,.4);animation:pulse 3s ease-in-out infinite}
  @keyframes pulse{0%,100%{transform:scale(1);opacity:.55}50%{transform:scale(1.08);opacity:.15}}
  h1{margin:0;font-size:24px;letter-spacing:-.5px}
  h1 span{color:var(--ind)}
  .sub{margin:7px 0 0;color:var(--dim);font-size:13.5px;line-height:1.8}
  .drop{margin-top:18px;border:1.5px dashed #2c3350;border-radius:22px;padding:26px 18px;text-align:center;
    background:linear-gradient(180deg,rgba(18,20,31,.95),rgba(13,16,24,.95));transition:border-color .25s,transform .2s}
  .drop:active{transform:scale(.995)}
  .drop.has{border-style:solid;border-color:rgba(124,140,255,.5)}
  .drop .big{width:56px;height:56px;margin:0 auto 12px;border-radius:18px;display:flex;align-items:center;
    justify-content:center;background:rgba(124,140,255,.12);border:1px solid rgba(124,140,255,.35)}
  .drop .big svg{width:26px;height:26px;stroke:var(--ind);fill:none;stroke-width:1.8}
  .drop p{margin:0 0 14px;color:var(--dim);font-size:13px;line-height:1.8}
  .pick{height:48px;padding:0 20px;border-radius:14px;border:0;font-family:inherit;font-size:15px;
    font-weight:800;color:#0a0c14;background:linear-gradient(180deg,var(--ind),var(--ind2));cursor:pointer}
  input[type=file]{display:none}
  .preview{margin-top:16px;position:relative;border-radius:20px;overflow:hidden;border:1px solid var(--line);
    background:var(--card2);display:flex;justify-content:center}
  .preview img{max-width:100%;max-height:300px;display:block;object-fit:contain}
  .timer{position:absolute;inset-inline-start:10px;top:10px;background:rgba(10,12,20,.82);
    border:1px solid rgba(124,140,255,.35);color:#c7cdff;font-size:12px;padding:4px 9px;border-radius:9px}
  .scan{margin-top:16px;text-align:center}
  .bar{height:8px;border-radius:99px;background:#151a28;overflow:hidden;border:1px solid var(--line)}
  .bar i{display:block;height:100%;width:0%;background:linear-gradient(90deg,var(--ind2),var(--ind));
    transition:width .5s ease}
  .scan p{margin:9px 0 0;color:var(--dim);font-size:12.5px}
  .msg{margin-top:14px;padding:13px 15px;border-radius:14px;font-size:14px;line-height:1.8;
    border:1px solid rgba(239,68,68,.35);background:rgba(239,68,68,.09);color:#fca5a5}
  .links{display:grid;gap:10px;margin-top:14px}
  .lnk{display:flex;align-items:center;gap:12px;padding:14px;border-radius:17px;text-decoration:none;
    background:var(--card);border:1px solid var(--line);color:var(--txt);transition:transform .15s,border-color .2s}
  .lnk:active{transform:translateY(1px)}
  .lnk .ico{width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;
    background:rgba(124,140,255,.12);border:1px solid rgba(124,140,255,.3);font-size:16px;font-weight:900;color:#c7cdff}
  .lnk .t{flex:1}
  .lnk b{display:block;font-size:14.5px}
  .lnk span{display:block;margin-top:2px;font-size:11.5px;color:var(--dim)}
  .lnk .go{color:var(--ind);font-size:18px}
  .temp{margin-top:12px;padding:12px 14px;border-radius:14px;background:var(--card2);
    border:1px solid var(--line);font-size:11.5px;color:var(--dim);line-height:1.8}
  .temp code{display:block;margin-top:6px;direction:ltr;unicode-bidi:plaintext;color:#aab4ff;
    font-size:10.5px;word-break:break-all;font-family:ui-monospace,Menlo,monospace}
  h3{margin:26px 0 10px;font-size:16px;color:var(--dim)}
  .signs{display:grid;gap:9px}
  .sign{display:flex;gap:11px;align-items:flex-start;padding:13px 14px;border-radius:15px;
    background:var(--card);border:1px solid var(--line);font-size:13.5px;line-height:1.75}
  .sign .dot{width:9px;height:9px;border-radius:50%;background:var(--amber);flex:0 0 auto;margin-top:7px}
  .note{margin:0 0 10px;color:var(--dim);font-size:12.5px;line-height:1.8}
  .notice{margin:0 0 12px;padding:13px 15px;border-radius:16px;font-size:12.5px;line-height:1.85;
    background:rgba(251,191,36,.08);border:1px solid rgba(251,191,36,.36);color:#f4e2b6}
  .notice b{display:block;margin-bottom:6px;font-size:13px;color:var(--amber)}
  .notice ul{margin:0;padding-inline-start:16px}
  .notice li{margin:5px 0}
  .prov .ico{background:rgba(251,191,36,.1);border-color:rgba(251,191,36,.3);color:#f4e2b6}
  h3.first{margin-top:18px}
  .honest{margin-top:20px;padding:14px 15px;border-radius:18px;font-size:13px;line-height:1.95;
    background:rgba(124,140,255,.07);border:1px solid rgba(124,140,255,.26);color:#c7cdff}
  footer{margin-top:24px;text-align:center;color:var(--dim);font-size:12px;line-height:1.9}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="mark"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg></div>
    <h1>غريب<span>.</span></h1>
    <p class="sub">حد بيكلمك ومش عارفه؟ ارفع صورته، وهنجهزلك بحث عكسي عنها، ومعاه علامات الحسابات المزيفة.</p>
  </header>

  <h3 class="first">الطريقة الأولى: ارفع الصورة عند ياندكس بنفسك</h3>
  <p class="note">الصورة بتروح لياندكس على طول من عندك، ومش بتتخزن عندنا خالص.</p>
  <div class="links prov">
    <a class="lnk" href="https://yandex.com/images/" target="_blank" rel="noopener">
      <span class="ico">↗</span><span class="t"><b>Yandex Images</b><span>دوس على «Image search» وارفع الصورة هناك</span></span><span class="go">›</span></a>
  </div>

  <h3>الطريقة التانية: لينك مؤقت من عندنا (جوجل وياندكس)</h3>
  <div class="notice" id="notice">
    <b>اقرا ده قبل ما ترفع</b>
    <ul>
      <li>الصورة بتتمسح من عندنا بعد ١٠ دقايق، بس لما تفتح البحث اللينك المؤقت بيتبعت لجوجل وياندكس، وممكن هما يحتفظوا بنسخة عندهم.</li>
      <li>متارفعش صورة خاصة أو حساسة.</li>
      <li>لو البحث طلّع نتيجة، دي علامة تساعدك تسأل، مش دليل إن حد منتتحل شخصيتك. ولو مطلّعش نتيجة، ده مش معناه إن الشخص حقيقي.</li>
    </ul>
  </div>

  <section class="drop" id="drop">
    <div class="big"><svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="M4 17l5-4 4 3 3-2 4 3"/></svg></div>
    <p>اختار صورة من تلفونك (سكرين شوت أو صورة البروفايل).<br>هنحتفظ بيها في الذاكرة ١٠ دقايق بس، وبعدها بتتمسح.</p>
    <button type="button" class="pick" id="pick">اختار صورة</button>
    <input type="file" id="file" accept="image/jpeg,image/png,image/webp,image/gif">
  </section>

  <div class="msg hidden" id="msg"></div>

  <div class="preview hidden" id="preview">
    <img id="thumb" alt="">
    <div class="timer" id="timer">١٠:٠٠</div>
  </div>

  <div class="scan hidden" id="scan">
    <div class="bar"><i id="fill"></i></div>
    <p id="scanText">بنرفع الصورة وبنحسب اللينكات…</p>
  </div>

  <section class="hidden" id="out">
    <div class="links" id="links"></div>
    <div class="temp">
      اللينك المؤقت اللي اللينكات دي بتشتغل عليه:
      <code id="tempUrl"></code>
    </div>
  </section>

  <h3>علامات إن الحساب مش حقيقي</h3>
  <div class="signs">
    <div class="sign"><span class="dot"></span><span>الصورة شكلها صورة ستوك أو شخصية مشهورة، أو مكررة في بروفايلات كتير.</span></div>
    <div class="sign"><span class="dot"></span><span>الحساب جديد، أو فيه صور قليلة أوي أو مفيش.</span></div>
    <div class="sign"><span class="dot"></span><span>مفيش أصدقاء مشتركين ولا أي تاريخ واضح.</span></div>
    <div class="sign"><span class="dot"></span><span>بيرفض مكالمة صوت أو فيديو، أو دايمًا عنده عذر.</span></div>
    <div class="sign"><span class="dot"></span><span>بيستعجلك على حاجة، أو بيخوّفك إنك هتخسر فرصة.</span></div>
    <div class="sign"><span class="dot"></span><span>بيطلب كود أو فلوس، أو يقولك «الكود ده ابعتهولي».</span></div>
    <div class="sign"><span class="dot"></span><span>بيحاول ينقل الكلام لتطبيق تاني بسرعة.</span></div>
  </div>

  <div class="honest">
    إحنا مش بنقولك مين صاحب الصورة، ولا بنجيب اسم ولا حسابات ولا أي بيانات عن الناس.
    اللي بيحصل بس إن صورتك بتتحفظ في ذاكرة السيرفر تحت لينك عشوائي، وبيتبني منه لينكات البحث العكسي.
    الصورة بتتمسح بعد ١٠ دقايق أوتوماتيك، ومش بتتكتب على قرص. اللي بيتبعت برّه هو اللينك المؤقت، ولما تفتحه جوجل أو ياندكس بيسحبوا الصورة، وممكن يحتفظوا بنسخة عندهم.
  </div>

  <footer>
    البحث العكسي بيحصل على مواقع جوجل وياندكس نفسها، مش عندنا.<br>
    لو السيرفر كان نايم، أول فتح بياخد حوالي دقيقة.
  </footer>
</div>

<script>
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var drop = $('drop'), pick = $('pick'), file = $('file'), msg = $('msg');
  var preview = $('preview'), thumb = $('thumb'), timer = $('timer');
  var scan = $('scan'), fill = $('fill'), scanText = $('scanText');
  var out = $('out'), links = $('links'), tempUrl = $('tempUrl');
  var tick = null, endsAt = 0;

  function showMsg(t) { msg.textContent = t; msg.className = 'msg'; }
  function hideMsg() { msg.className = 'msg hidden'; }

  pick.addEventListener('click', function () { file.click(); });
  drop.addEventListener('click', function (e) { if (e.target === drop) file.click(); });

  function countdown() {
    var left = Math.max(0, Math.round((endsAt - Date.now()) / 1000));
    var m = Math.floor(left / 60), s = left % 60;
    timer.textContent = m + ':' + (s < 10 ? '0' + s : s);
    if (left <= 0) { clearInterval(tick); timer.textContent = 'خلصت المدة'; }
  }

  file.addEventListener('change', function () {
    var f = file.files && file.files[0];
    if (!f) return;
    if (!/^image\//.test(f.type)) { showMsg('اختار صورة بس.'); return; }
    if (f.size > 6 * 1024 * 1024) { showMsg('الصورة كبيرة أوي، أقصى حجم ٦ ميجا.'); return; }
    hideMsg();
    var reader = new FileReader();
    reader.onload = function () { upload(reader.result, f.type); };
    reader.readAsDataURL(f);
    thumb.src = URL.createObjectURL(f);
    preview.classList.remove('hidden');
    drop.classList.add('has');
  });

  function upload(dataUrl, ctype) {
    scan.classList.remove('hidden');
    out.classList.add('hidden');
    fill.style.width = '35%';
    scanText.textContent = 'بنرفع الصورة…';
    fetch('/api/upload', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ data: dataUrl, type: ctype })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d.ok) {
        scan.classList.add('hidden');
        showMsg(d.error || 'الرفع فشل.');
        return;
      }
      fill.style.width = '100%';
      scanText.textContent = 'جاهز. اللينكات تحت.';
      setTimeout(function () { scan.classList.add('hidden'); }, 500);
      endsAt = Date.now() + (d.expires_in || 600) * 1000;
      clearInterval(tick); countdown(); tick = setInterval(countdown, 1000);
      tempUrl.textContent = d.url;
      links.innerHTML = (d.links || []).map(function (l) {
        return '<a class="lnk" href="' + l.url + '" target="_blank" rel="noopener">' +
          '<span class="ico">↗</span><span class="t"><b>' + l.name + '</b><span>' + l.hint + '</span></span>' +
          '<span class="go">›</span></a>';
      }).join('');
      out.classList.remove('hidden');
      out.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }).catch(function () {
      scan.classList.add('hidden');
      showMsg('مش عارف أوصل للسيرفر. جرّب تاني.');
    });
  }
})();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "Ghareeb/" + VERSION

    def _send(self, code, body, ctype, extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False),
                   "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BYTES * 2:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8", "replace") or "{}")
        except Exception:
            return {}

    def _base_url(self):
        host = self.headers.get("Host") or "localhost"
        proto = self.headers.get("X-Forwarded-Proto") or "https"
        if host.startswith(("localhost", "127.0.0.1")) and not self.headers.get("X-Forwarded-Proto"):
            proto = "http"
        return "%s://%s" % (proto, host)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/healthz":
            self._send(200, b"ok", "text/plain; charset=utf-8")
        elif path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif path.startswith("/p/"):
            token = path[3:]
            item = get_image(token) if re.match(r"^[A-Za-z0-9_-]{10,64}$", token or "") else None
            if not item:
                self._send(404, "الصورة انتهت أو مش موجودة.", "text/plain; charset=utf-8",
                           {"Cache-Control": "no-store"})
                return
            self._send(200, item["raw"], item["type"],
                       {"Cache-Control": "no-store, max-age=0", "X-Robots-Tag": "noindex"})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        if urlparse(self.path).path != "/api/upload":
            self._json({"error": "not found"}, 404)
            return
        data = self._body()
        raw_b64 = data.get("data") or ""
        m = re.match(r"^data:(image/[a-z+.-]+);base64,(.*)$", raw_b64, re.S)
        if not m:
            self._json({"ok": False, "error": "مش عارف أقرا الصورة دي."})
            return
        ctype = (data.get("type") or m.group(1) or "").lower()
        if ctype not in ALLOWED:
            ctype = m.group(1).lower()
        try:
            raw = base64.b64decode(m.group(2), validate=False)
        except Exception:
            self._json({"ok": False, "error": "الصورة وصلت مش سليمة، جرّب تاني."})
            return
        token, err = put_image(raw, ctype)
        if err:
            self._json({"ok": False, "error": err})
            return
        url = "%s/p/%s" % (self._base_url(), token)
        self._json({"ok": True, "token": token, "url": url,
                    "expires_in": TTL, "links": search_links(url)})

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    port = DEFAULT_PORT
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    threading.Thread(target=sweeper, daemon=True).start()
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    print("%s شغال على %s:%d" % (APP_NAME, host, port))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
