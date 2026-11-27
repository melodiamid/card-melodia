import os
import json,re,time,threading,datetime,webbrowser,urllib.request,base64
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'cache';CACHE.mkdir(exist_ok=True)
STATE={'multiple':[],'a':None,'b':None,'multipleSettings':{'animation':'fan','duration':12,'showPrice':True,'holographic':False,'priceFont':28},'aSettings':{'animation':'tilt','duration':12,'showPrice':True,'holographic':False,'priceFont':28},'bSettings':{'animation':'scan','duration':12,'showPrice':True,'holographic':False,'priceFont':28},'updated':0}
DYNAMIC_FILE=ROOT/'dinamica_9.json'
DYNAMIC_DEFAULT={'title':'Dinámica de energías','price':'$100 MXN','cards':[{'image':'/dinamica_assets/energy_'+str(i+1)+'.webp','user':''} for i in range(8)],'settings':{'titleSize':54,'priceSize':40,'userSize':26,'titleColor':'#ffffff','priceColor':'#ffffff','userColor':'#ffffff','labelBg':'#192632','effect':'float','speed':6,'cardScale':100},'updated':0}
def load_dynamic():
 try:
  data=json.loads(DYNAMIC_FILE.read_text(encoding='utf-8'))
  if isinstance(data,dict) and isinstance(data.get('cards'),list):
   data['cards']=(data['cards'][:8]+DYNAMIC_DEFAULT['cards'][len(data['cards']):])[:8]
   data['settings']={**DYNAMIC_DEFAULT['settings'],**data.get('settings',{})}
   return data
 except (OSError,ValueError):pass
 return json.loads(json.dumps(DYNAMIC_DEFAULT))
DYNAMIC=load_dynamic()
DYNAMIC_ASSETS=ROOT/'dinamica_assets';DYNAMIC_ASSETS.mkdir(exist_ok=True)
DIAG={'status':'Sin consultar','events':[]};LOCK=threading.RLock();FX={'rate':None,'updated':0,'source':'No disponible'}
def _parse_advfn_close(html):
 """Read Cierre ONLY from the Cotización Dólar widget; never substitute Último."""
 from html import unescape
 raw=unescape(html)
 raw=re.sub(r'<(script|style)\b[^>]*>.*?</\1>',' ',raw,flags=re.I|re.S)
 text=re.sub(r'(?i)</(?:td|tr|div|li|p|span|br|th)>',' ',raw)
 text=re.sub(r'<[^>]+>',' ',text)
 text=re.sub(r'\s+',' ',text)
 heading=re.search(r'Cotizaci[oó]n\s+D[oó]lar',text,re.I)
 if not heading:raise ValueError('No se encontró Cotización Dólar')
 section=text[heading.end():heading.end()+2500]
 # The widget has Último, Variación, Hora, Apertura, Cierre in that order.
 match=re.search(r'\bCierre\s*[:=]?\s*(?:MX\$|\$)?\s*(\d{1,3}(?:[.,]\d{3,6})?)\b',section,re.I)
 if not match:raise ValueError('ADVFN no publicó Cierre en Cotización Dólar')
 rate=float(match.group(1).replace(',','.'))
 if not 10<rate<35:raise ValueError('Cierre fuera del rango esperado')
 return rate

def _advfn_via_browser():
 """Use the installed Chromium to execute the widget scripts when static HTML lacks the rate."""
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=False,args=['--window-size=380,300','--window-position=10,10'])
  try:
   page=browser.new_page(locale='es-MX')
   page.goto('https://mx.advfn.com/divisas/cotizacion-dolar',wait_until='domcontentloaded',timeout=35000)
   for _ in range(12):
    page.wait_for_timeout(1000)
    try:return _parse_advfn_close(page.content())
    except ValueError:pass
   raise ValueError('Chromium abrió ADVFN, pero el recuadro Cierre no apareció')
  finally:browser.close()

def exchange_rate(force=False):
 if not force and FX.get('rate') and time.time()-FX.get('updated',0)<1800:return dict(FX)
 url='https://mx.advfn.com/divisas/cotizacion-dolar'
 errors=[]
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36','Accept-Language':'es-MX,es;q=0.9','Accept':'text/html'})
  with urllib.request.urlopen(req,timeout=12) as response:page=response.read(2500000).decode('utf-8','replace')
  rate=_parse_advfn_close(page)
 except Exception as e:
  errors.append('HTML: '+str(e)[:160])
  try:rate=_advfn_via_browser()
  except Exception as e:errors.append('Chromium: '+str(e)[:160]);rate=None
 if rate is not None:
  FX.update(rate=rate,updated=time.time(),source='ADVFN México · Cierre',stale=False,error=None)
  savecache('fx_advfn_cierre.json',FX)
  return dict(FX)
 previous=readcache('fx_advfn_cierre.json')
 if isinstance(previous,dict):
  try:
   old=float(previous.get('rate') or 0)
   if 10<old<35:FX.update(rate=old,updated=previous.get('updated',0),source='ADVFN México · Cierre (guardado)',stale=True)
  except (ValueError,TypeError):pass
 FX['error']='Cierre ADVFN no disponible. '+'; '.join(errors)
 FX['stale']=bool(FX.get('rate'))
 return dict(FX)

def readcache(k):
 try:return json.loads((CACHE/k).read_text('utf-8'))
 except Exception:return None
def savecache(k,v):
 (CACHE/k).write_text(json.dumps(v,ensure_ascii=False),encoding='utf-8')
def price(raw):
 for k in ('latest_price','latestPrice','market_price','marketPrice','price'):
  v=raw.get(k)
  if isinstance(v,dict):v=v.get('value') or v.get('amount')
  try:
   v=float(v)
   if 0<v<1000000:return round(v,2)
  except (ValueError,TypeError):pass
 return None
def normalize_date(value):
 if not value:return ''
 if isinstance(value,(int,float)):
  try:return datetime.datetime.fromtimestamp(value/1000 if value>1e11 else value,datetime.timezone.utc).date().isoformat()
  except (ValueError,OverflowError,OSError):return ''
 text=str(value).strip()
 for fmt in ('%Y-%m-%d','%Y-%m-%dT%H:%M:%S','%b %d, %Y','%B %d, %Y','%m/%d/%Y'):
  try:return datetime.datetime.strptime(text[:19] if fmt=='%Y-%m-%dT%H:%M:%S' else text,fmt).date().isoformat()
  except ValueError:pass
 return text[:10] if re.match(r'^\d{4}-\d{2}-\d{2}',text) else ''
def add_set_summaries(sets):
 for item in sets:
  item['date']=normalize_date(item.get('date'))
  cache=readcache('cards_'+str(item['id'])+'.json')
  prices=[c.get('price') for c in (cache or {}).get('cards',[]) if isinstance(c.get('price'),(int,float)) and c['price']>0]
  item['price_summary']={'min':min(prices),'max':max(prices),'count':len(prices),'currency':'USD','cached':True} if prices else None
 return sets
def collect_sets(lang,refresh=False):
 key='sets_'+lang+'.json';cached=readcache(key)
 if cached and not refresh:return {**cached,'sets':add_set_summaries(cached.get('sets',[])),'cache':True,'cache_age_seconds':round(time.time()-cached.get('updated',time.time()))}
 found={};existing_ids={str(x.get('id')) for x in (cached or {}).get('sets',[])};diag={'language':lang,'urls':[],'errors':[],'headless':False,'count':0,'source':'Collectr'}
 def add(x):
  if not isinstance(x,dict):return
  gid=next((x[k] for k in ('catalog_group_id','catalogGroupId','group_id','groupId') if x.get(k)),None)
  slug=next((x[k] for k in ('web_slug_group','webSlugGroup','slug','web_slug') if x.get(k)),None)
  if not str(gid or '').isdigit() or not isinstance(slug,str) or not re.fullmatch('[a-z0-9-]{2,140}',slug):return
  name=next((x[k] for k in ('catalog_group_name','catalogGroupName','group_name','groupName','name') if x.get(k)),slug)
  logo=next((x[k] for k in ('group_image_url','groupImageUrl','logo_url','logoUrl','image_url','imageUrl') if x.get(k)),'')
  date=next((x[k] for k in ('release_date','releaseDate','released_at','releasedAt','releaseDateUtc','release_date_utc','date_released') if x.get(k)),'')
  found[str(gid)]={'id':str(gid),'slug':slug,'name':str(name),'logo':str(logo),'date':normalize_date(date),'language':lang}
 def walk(x,d=0):
  if d>12:return
  if isinstance(x,dict):
   add(x)
   for v in x.values():
    if isinstance(v,(dict,list)):walk(v,d+1)
  elif isinstance(x,list):
   for v in x[:3000]:walk(v,d+1)
 def response(r):
  if 'getcollectr.com' not in r.url:return
  try:
   if len(diag['urls'])<60:diag['urls'].append({'path':urlsplit(r.url).path,'status':r.status})
   if r.status==200 and 'json' in r.headers.get('content-type',''):walk(r.json())
  except Exception as e:diag['errors'].append(str(e)[:140])
 def scan(page):
  entries=page.evaluate(r"""() => {
   const dateRx=/^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}$/;
   const result=[], seen=new Set();
   for(const e of document.querySelectorAll('a[href], [role="link"], [data-group-id]')){
    const u=e.getAttribute('href')||e.getAttribute('data-href')||'';
    if(!u.includes('groupId=')&&!e.dataset.groupId)continue;
    const text=(e.innerText||'').trim();
    const near=e.closest('article,li,[class*="card"],[class*="Card"],a')||e;
    const all=(near.innerText||text).trim();
    const date=all.split('\n').map(t=>t.trim()).find(t=>dateRx.test(t))||'';
    const img=near.querySelector('img')?.src||e.querySelector('img')?.src||'';
    const id=e.dataset.groupId||new URL(u,location.href).searchParams.get('groupId')||'';
    const slug=(new URL(u,location.href).pathname.split('/').filter(Boolean).pop()||'');
    const lines=all.split('\n').map(x=>x.trim()).filter(Boolean);
    const name=lines.find(x=>x!==date&&!/^\d+ cards?$/i.test(x)&&!/^\$/.test(x))||'';
    if(id&&!seen.has(id)){seen.add(id);result.push({id,slug,name,img,date})}
   }
   return result;
  }""")
  for x in entries:
   gid=str(x.get('id') or '');slug=x.get('slug') or ''
   if gid.isdigit() and re.fullmatch('[a-z0-9-]{2,140}',slug):
    old=found.get(gid,{})
    found[gid]={'id':gid,'slug':slug,'name':x.get('name') or old.get('name',slug),'logo':x.get('img') or old.get('logo',''),'date':normalize_date(x.get('date')) or old.get('date',''),'language':lang}
 def scan_visible(page):
  # Las tarjetas de Collectr son <li> con navegación JS, no enlaces <a>.
  # El ID real se encuentra en group_XXXXX.png del logo.
  entries=page.evaluate(r"""() => {
   const out=[];
   for(const li of document.querySelectorAll('li')){
    const img=li.querySelector('img[alt][src*="catalog-groups/group_"]');
    if(!img)continue;
    const match=img.src.match(/\/group_(\d+)\.(?:png|jpe?g|webp)/i);
    if(!match)continue;
    const lines=(li.innerText||'').split('\n').map(v=>v.trim()).filter(Boolean);
    const date=lines.find(v=>/^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}$/.test(v))||'';
    const countLine=lines.find(v=>/^\d+\s+cards?$/i.test(v))||'';
    const name=img.getAttribute('alt')||'';
    const anchor=li.querySelector('a[href*="groupId="]');
    const url=anchor?.href||'';
    out.push({id:match[1],name,logo:img.src,date,count:countLine,url});
   }
   return out;
  }""")
  for x in entries:
   gid=str(x.get('id') or '');name=(x.get('name') or '').strip()
   if not gid.isdigit() or not name:continue
   slug=re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')
   url=x.get('url') or ''
   if url:
    actual=urlsplit(url).path.rstrip('/').split('/')[-1]
    if re.fullmatch('[a-z0-9-]{2,140}',actual):slug=actual
   old=found.get(gid,{})
   found[gid]={'id':gid,'slug':slug,'name':name,'logo':x.get('logo') or old.get('logo',''),'date':normalize_date(x.get('date')) or old.get('date',''),'card_count':int(re.search(r'\d+',x.get('count') or '0').group()),'language':lang}
  return entries

 try:
  from playwright.sync_api import sync_playwright
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=False,args=['--window-size=380,300','--window-position=0,0'])
   try:
    page=browser.new_page(viewport={'width':1440,'height':900});page.on('response',response)
    # Ventana física pequeña, pero página con resolución completa para Collectr.
    try:
     cdp=page.context.new_cdp_session(page)
     win=cdp.send('Browser.getWindowForTarget')
     cdp.send('Browser.setWindowBounds',{'windowId':win['windowId'],'bounds':{'windowState':'minimized'}})
    except Exception:pass
    page.goto('https://app.getcollectr.com/sets/category/3',wait_until='domcontentloaded',timeout=45000)
    page.wait_for_timeout(2500);diag['title']=page.title();diag['current_url']=page.url
    if lang!='English':
     for get in (lambda:page.get_by_role('button',name=lang,exact=True),lambda:page.get_by_text(lang,exact=True)):
      try:
       el=get().first
       if el.is_visible(timeout=500):el.click(timeout=1500);page.wait_for_timeout(1500);break
      except Exception:pass
    idle=0;previous=0
    for step in range(180):
     scan(page);scan_visible(page)
     page.evaluate("""() => {for(const e of [document.scrollingElement,...document.querySelectorAll('*')])if(e&&e.scrollHeight>e.clientHeight+140&&e.clientHeight>150)e.scrollTop=Math.min(e.scrollHeight,e.scrollTop+Math.max(180,e.clientHeight*.7))}""")
     if step%10==0:
      for label in ('Load More','Show More','View more','Next'):
       try:
        b=page.get_by_role('button',name=label,exact=True).first
        if b.is_visible(timeout=120) and b.is_enabled():b.click(timeout=1200);break
       except Exception:pass
     page.wait_for_timeout(180)
     idle=idle+1 if len(found)==previous else 0;previous=len(found)
     if idle>=18 and len(found)>=10:break
     if existing_ids and step>=12 and len(found)>=12 and len(set(found)-existing_ids)==0 and idle>=8:break
    scan(page);diag['steps']=step+1;diag['visible_sets']=scan_visible(page)[:20];diag['visible_count']=len(page.locator('li:has(img[src*="catalog-groups/group_"])').all())
   finally:browser.close()
 except Exception as e:diag['errors'].append(type(e).__name__+': '+str(e)[:500])
 diag['count']=len(found)
 with LOCK:DIAG.clear();DIAG.update(diag)
 if not found:
  if cached:return {**cached,'sets':add_set_summaries(cached.get('sets',[])),'cache':True,'warning':'Collectr no respondió; copia guardada'}
  raise RuntimeError('Collectr no devolvió expansiones. Revisa /api/diagnostic')
 merged={x['id']:x for x in cached.get('sets',[])} if cached else {}
 for x in found.values():merged[x['id']]={**merged.get(x['id'],{}),**{k:v for k,v in x.items() if v}}
 sets=add_set_summaries(sorted(merged.values(),key=lambda x:(normalize_date(x.get('date')),x['name']),reverse=True))
 result={'sets':sets,'total':len(sets),'source':'Collectr','updated':time.time()};savecache(key,result);return result
def collect_cards(gid,slug,refresh=False):
 if not re.fullmatch(r'\d{1,10}',gid) or not re.fullmatch('[a-z0-9-]{2,140}',slug):raise ValueError('Expansión inválida')
 key='cards_'+gid+'.json';cached=readcache(key)
 if cached and not refresh:return {**cached,'cache':True,'cache_age_seconds':round(time.time()-cached.get('updated',time.time()))}
 found={};errors=[];offsets=set()
 def response(r):
  if 'api-v2.getcollectr.com/catalog?' not in r.url:return
  q=parse_qs(urlsplit(r.url).query)
  if q.get('groupId',[''])[0]!=gid:return
  try:
   if r.status!=200:errors.append('HTTP '+str(r.status));return
   payload=r.json();offsets.add(q.get('offset',['0'])[0])
   for x in payload.get('data',[]):
    cid=str(x.get('product_id') or '')
    if cid:found[cid]={'id':cid,'name':str(x.get('product_name') or cid),'image':str(x.get('image_url') or ''),'price':price(x),'number':str(x.get('card_number') or ''),'source':'Collectr'}
  except Exception as e:errors.append(str(e)[:200])
 try:
  from playwright.sync_api import sync_playwright
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=False,args=['--window-size=380,300','--window-position=0,0'])
   try:
    page=browser.new_page(viewport={'width':1440,'height':900});page.on('response',response)
    # Ventana física pequeña, pero página con resolución completa para Collectr.
    try:
     cdp=page.context.new_cdp_session(page)
     win=cdp.send('Browser.getWindowForTarget')
     cdp.send('Browser.setWindowBounds',{'windowId':win['windowId'],'bounds':{'windowState':'minimized'}})
    except Exception:pass
    page.goto('https://app.getcollectr.com/sets/category/3/'+slug+'?groupId='+gid+'&cardType=cards&sortType=price&sortOrder=DESC',wait_until='domcontentloaded',timeout=45000)
    page.wait_for_timeout(2300);idle=0;previous=0
    for step in range(180):
     page.evaluate("""() => {for(const e of [document.scrollingElement,...document.querySelectorAll('*')])if(e&&e.scrollHeight>e.clientHeight+140&&e.clientHeight>150)e.scrollTop=Math.min(e.scrollHeight,e.scrollTop+Math.max(180,e.clientHeight*.7))}""")
     page.wait_for_timeout(180)
     idle=idle+1 if len(found)==previous else 0;previous=len(found)
     if idle>=60:break
   finally:browser.close()
 except Exception as e:errors.append(type(e).__name__+': '+str(e)[:350])
 if not found:
  if cached:return {**cached,'cache':True,'warning':'Collectr no respondió; copia guardada'}
  raise RuntimeError('Collectr no devolvió cartas. '+('; '.join(errors[:2])))
 cards=sorted(found.values(),key=lambda x:(x['price'] is None,-(x['price'] or 0)))
 result={'cards':cards,'total':len(cards),'source':'Collectr','updated':time.time(),'offsets':sorted(offsets)};savecache(key,result);return result
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
 def sendjson(self,data,status=200):
  raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store, no-cache, must-revalidate');self.send_header('Pragma','no-cache');self.end_headers()
  try:self.wfile.write(raw)
  except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
 def do_GET(self):
  u=urlsplit(self.path);q=parse_qs(u.query)
  try:
   if u.path=='/api/diagnostic':return self.sendjson(DIAG)
   if u.path=='/api/ping':return self.sendjson({'ok':True})
   if u.path in ('/api/dinamica9','/api/dinamica8'):return self.sendjson(DYNAMIC)
   if u.path=='/api/fx':return self.sendjson(exchange_rate(q.get('refresh',['0'])[0]=='1'))
   if u.path=='/api/state':return self.sendjson(STATE)
   if u.path=='/api/sets':
    lang=q.get('language',['English'])[0]
    if lang not in ('English','Japanese','Chinese','PokeDex'):return self.sendjson({'error':'Idioma inválido'},400)
    return self.sendjson(collect_sets(lang,q.get('refresh',['0'])[0]=='1'))
   if u.path=='/api/cards':return self.sendjson(collect_cards(q.get('id',[''])[0],q.get('slug',[''])[0],q.get('refresh',['0'])[0]=='1'))
   if u.path in ('/dinamica','/dinamica/'):self.path='/dinamica.html'
   if u.path in ('/dinamica-overlay','/dinamica-overlay/','/dinamica-overlay.html'):self.path='/dinamica_overlay.html'
   if u.path=='/':self.path='/index.html'
   return super().do_GET()
  except Exception as e:return self.sendjson({'error':str(e)},502)
 def do_POST(self):
  path=urlsplit(self.path).path
  if path in ('/api/dinamica9','/api/dinamica8'):
   try:
    size=int(self.headers.get('Content-Length','0'))
    if size<2 or size>12000000:return self.sendjson({'error':'Solicitud demasiado grande'},413)
    obj=json.loads(self.rfile.read(size))
    if not isinstance(obj,dict):raise ValueError('Formato inválido')
    title=str(obj.get('title',''))[:120]
    price=str(obj.get('price',''))[:80]
    cards=obj.get('cards',[])
    if not isinstance(cards,list) or len(cards)!=8:raise ValueError('Se requieren 8 cartas')
    cleaned=[]
    with LOCK:
     for i,c in enumerate(cards):
      if not isinstance(c,dict):raise ValueError('Carta inválida')
      user=str(c.get('user',''))[:80]
      image=str(c.get('image',''))
      if image.startswith('data:'):
       match=re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)',image)
       if not match:raise ValueError('Imagen inválida en carta '+str(i+1))
       blob=base64.b64decode(match.group(2),validate=True)
       if len(blob)>1800000:raise ValueError('Imagen mayor a 1.8 MB en carta '+str(i+1))
       ext={'png':'png','jpeg':'jpg','webp':'webp'}[match.group(1)]
       for old in DYNAMIC_ASSETS.glob('card_'+str(i+1)+'.*'):old.unlink()
       name='card_'+str(i+1)+'.'+ext
       (DYNAMIC_ASSETS/name).write_bytes(blob)
       image='/dinamica_assets/'+name
      elif image and not (image.startswith('/dinamica_assets/') or image.startswith('https://') or image.startswith('http://')):
       raise ValueError('Ruta de imagen no permitida')
      cleaned.append({'image':image,'user':user})
     settings=obj.get('settings',{})
     if not isinstance(settings,dict):settings={}
     clean_settings={}
     for k,lo,hi in [('titleSize',12,120),('priceSize',12,100),('userSize',10,70),('speed',2,20),('cardScale',55,130)]:
      try:clean_settings[k]=max(lo,min(hi,int(settings.get(k,DYNAMIC_DEFAULT['settings'][k]))))
      except (TypeError,ValueError):clean_settings[k]=DYNAMIC_DEFAULT['settings'][k]
     for k in ('titleColor','priceColor','userColor','labelBg'):
      v=str(settings.get(k,DYNAMIC_DEFAULT['settings'][k]))
      clean_settings[k]=v if re.fullmatch(r'#[0-9a-fA-F]{6}',v) else DYNAMIC_DEFAULT['settings'][k]
     effect=str(settings.get('effect','float'))
     clean_settings['effect']=effect if effect in ('none','float','sway','spin','pulse') else 'float'
     DYNAMIC.update({'title':title,'price':price,'cards':cleaned,'settings':clean_settings,'updated':time.time()})
     DYNAMIC_FILE.write_text(json.dumps(DYNAMIC,ensure_ascii=False,indent=2),encoding='utf-8')
    return self.sendjson({'ok':True,'updated':DYNAMIC['updated']})
   except Exception as e:return self.sendjson({'error':str(e)},400)
  if path=='/api/back':
   try:
    size=int(self.headers.get('Content-Length','0'))
    if size<10 or size>2500000:return self.sendjson({'error':'Imagen demasiado grande'},413)
    obj=json.loads(self.rfile.read(size))
    lang=obj.get('language');data=obj.get('image','')
    if lang not in ('international','japanese'):return self.sendjson({'error':'Idioma inválido'},400)
    match=re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)',data)
    if not match:return self.sendjson({'error':'Usa una imagen PNG, JPG o WEBP'},400)
    blob=base64.b64decode(match.group(2),validate=True)
    if len(blob)>1600000:return self.sendjson({'error':'Imagen mayor a 1.6 MB'},413)
    ext={'png':'png','jpeg':'jpg','webp':'webp'}[match.group(1)]
    for old in ROOT.glob('reverso_personal_'+lang+'.*'):old.unlink()
    (ROOT/('reverso_personal_'+lang+'.'+ext)).write_bytes(blob)
    STATE['backs']=dict(STATE.get('backs',{}),**{lang:'/reverso_personal_'+lang+'.'+ext})
    STATE['updated']=time.time()
    return self.sendjson({'ok':True,'path':STATE['backs'][lang]})
   except Exception as e:return self.sendjson({'error':str(e)},400)
  if path!='/api/state':return self.sendjson({'error':'Ruta inválida'},404)
  try:
   size=int(self.headers.get('Content-Length','0'))
   if size>250000:return self.sendjson({'error':'Demasiado grande'},413)
   obj=json.loads(self.rfile.read(size))
   with LOCK:
    for k in ('multiple','a','b','multipleSettings','aSettings','bSettings'):
     if k in obj:STATE[k]=obj[k]
    STATE['updated']=time.time()
   return self.sendjson({'ok':True})
  except Exception as e:return self.sendjson({'error':str(e)},400)
if __name__=='__main__':
 url='http://127.0.0.1:8765/'
 try:server=ThreadingHTTPServer(('0.0.0.0',8765),Handler)
 except OSError as e:
  print('El puerto 8765 esta ocupado. Cierra la version anterior.',e,flush=True)
  print('NO SE ABRIRA UNA VERSION ANTIGUA. Cierra todas las consolas de CARD STUDIO e inicia de nuevo.',flush=True)
  raise SystemExit(1)
 print('CARD STUDIO abierto en '+url,flush=True)
 try:
  import socket
  sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
  sock.connect(('192.0.2.1',80))
  ip=sock.getsockname()[0];sock.close()
  print('CONTROL DESDE CELULAR: http://'+ip+':8765/',flush=True)
 except Exception:
  print('CONTROL DESDE CELULAR: consulta la IPv4 de tu PC con ipconfig y abre http://IP:8765/',flush=True)
 print('IMPORTANTE: solo red privada de confianza. No abras el puerto 8765 a Internet.',flush=True)
 threading.Timer(1.2,lambda:webbrowser.open(url+'dinamica.html' if os.environ.get('CARD_STUDIO_DINAMICA')=='1' else url)).start()
 server.serve_forever()
