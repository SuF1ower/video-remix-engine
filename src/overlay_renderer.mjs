import { callout } from './variety_overlays.mjs'
import { readFileSync, writeFileSync } from 'node:fs'
import { Resvg } from '@resvg/resvg-js'

const SANS = process.env.VRE_FONT_SANS || 'Microsoft YaHei'
const esc = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const gold = '#ffda32'
const ink = '#150f1e'
const white = '#fff'
const range = n => Array.from({length:n}, (_,i)=>i)
function label(s,x,y,size,fill,stroke=ink,width=0,extra='') {
  return `<text x="${x}" y="${y+size*.355}" font-size="${size}" font-weight="900"
    fill="${fill}" stroke="${stroke}" stroke-width="${width}" text-anchor="middle"
    stroke-linejoin="round" ${extra}>${esc(s)}</text>`
}
function burst(w,h,n,fill) {
  const points=range(n*2).map(i=>{
    const r = i%2 ? .65 : 1
    return [r*w*Math.cos(i*Math.PI/n),r*h*Math.sin(i*Math.PI/n)].join(',')
  })
  return `<polygon points="${points.join(' ')}" fill="${fill}" stroke="#241627" stroke-width="7"/>`
}
function draw(e) {
  const {w,h,text:s,kind,size=72}=e
  switch(kind) {
    case 'coin_rain':
      return range(24).map(i=>{
        const edge=Math.max(0,Math.min(490,w/2-50))
        const inner=Math.min(332,edge*.9)
        const x=(i%2 ? 1 : -1)*(inner+(edge-inner)*((i*73)%158)/158)
        return `<g transform="translate(${x},${(i*397)%1800-900}) rotate(${i*31%80-40}) scale(${.65+(i%5)*.105},1)">
          <circle cy="6" r="46" fill="#c55a08" stroke="#913406" stroke-width="3"/>
          <circle r="46" fill="url(#lemon)" stroke="#fff9ad" stroke-width="4"/>
          <circle r="36" fill="#ffb11f" stroke="#e98908" stroke-width="4"/>
          <path d="M-33 -25 Q-15 -47 10 -40" fill="none" stroke="white" stroke-width="5" stroke-linecap="round"/>
          ${label('¥',0,2,54,'#b04c03','#b04c03',3)}${label('¥',0,-2,54,'#fff899','#fff899',1)}
        </g>`
      }).join('')
    case 'confetti_burst':
      return range(104).map(i=>{
        // Keep a 245px clear radius around the portrait center on narrower layers.
        const edge=Math.max(0,Math.min(521,w/2-19))
        const inner=Math.min(edge,245+Math.max(0,540-w/2)*.5)
        const x=(i%2?1:-1)*(inner+(edge-inner)*((i*83)%276)/276)
        const color=['#ff3256','#ffdb28','#ff8acc','#18eadb','#ff7225'][i%5]
        return `<g transform="translate(${x},${i*389%1860-930}) rotate(${i*61})" fill="${color}">
          ${i%3 ? '<path d="M-8 -22Q7 -13 -6 1T-4 22L9 21Q0 15 11 0T6 -22Z"/>' :
            '<path d="M0 -19L5 -5 19 0 5 5 0 19 -5 5 -19 0 -5 -5Z"/>'}</g>`
      }).join('')
    case 'speed_lines':
      return range(86).map(i=>{
        const x=Math.sin(i*2*Math.PI/86)*w*.72
        const y=Math.cos(i*2*Math.PI/86)*h*.72
        const r=.42+(i*17%27)/100
        return `<path d="M${x-y*.012} ${y+x*.012} L${x*r} ${y*r} L${x+y*.012} ${y-x*.012}Z"
          fill="${i%4 ? white : gold}" opacity="${.46+i%4*.13}"/>`
      }).join('')
    case 'plus_one':
      return `<g transform="rotate(-7)">
        <rect x="-94" y="-46" width="188" height="104" rx="40" fill="#ae333b"/>
        <rect x="-94" y="-53" width="188" height="104" rx="40" fill="url(#livebtn)" stroke="#ffe690" stroke-width="8"/>
        ${label(s||'+1',0,-5,size,'#fff5a0','#92224d',6)}
        ${label(s||'+1',0,-7,size,'#fff5a0')}</g>`
    case 'comment_card': {
      const lines=e.line?[s,e.line]:s.match(/.{1,13}/gu)
      return `<g transform="translate(${-w/2+6},${-h/2+6})">
        <rect y="7" width="${w-12}" height="${h-20}" rx="38" fill="#241729" opacity=".25"/>
        <rect width="${w-12}" height="${h-20}" rx="38" fill="white"/>
        <circle cx="66" cy="69" r="42" fill="#ffe1e8"/>
        <circle cx="66" cy="58" r="15" fill="#da7899"/>
        <path d="M39 93Q66 51 93 93Q66 116 39 93" fill="#da7899"/>
        ${label('网友评论',190,39,28,'#777782')}
        ${lines.map((line,i)=>label(line,128,94+i*55,e.size||42,ink,ink,0,'style="text-anchor:start"')).join('')}
        <path transform="translate(${w-76},98)" d="M0 26C-60 -15 -16 -38 0 -16C16 -38 60 -15 0 26" fill="#fe335e"/>
      </g>`
    }
    case 'callout_tag':
      return callout(e, label)
    case 'live':
      return `${e.opaque?`<rect x="-540" y="-${h/2}" width="1080" height="${h}" fill="#111318"/>`:''}
        <rect x="-215" y="-128" width="430" height="62" rx="31" fill="#0d0f14" fill-opacity=".68" stroke="#ffffff" stroke-opacity=".85" stroke-width="3"/>
        <circle cx="-170" cy="-97" r="11" fill="#ff2e4d"/>
        ${label(s,16,-98,36,white,white,1)}
        <g transform="skewX(-6)">
          ${label(e.line,3,10,size||86,ink,ink,22)}
          ${label(e.line,0,4,size||86,'url(#lemon)',gold,3)}
        </g>
        ${e.accent?`${label(e.accent,2,86,40,ink,ink,14)}${label(e.accent,0,83,40,white,white,1)}`:''}`
    case 'live_pill':
      if (e.theme === 'clean') {
        return `<rect x="-460" y="-50" width="920" height="100" rx="50" fill="#fffcf5" fill-opacity=".95" stroke="#f0c96e" stroke-width="4"/>
          <rect x="-442" y="-34" width="246" height="68" rx="34" fill="#0b5d44"/>
          <circle cx="-410" cy="0" r="9" fill="#ff4d4f"/>
          ${label(s,-304,0,29,white,white,1)}
          ${label(e.line,34,1,42,'#e01e37','#e01e37',1.3)}
          <rect x="206" y="-29" width="232" height="58" rx="29" fill="#ffedd5" stroke="#f59e0b" stroke-width="2.5"/>
          ${label(e.accent||'1号链接 · 植源',322,0,27,'#b45309','#b45309',.8)}`
      }
      return `<rect x="-452" y="-44" width="904" height="88" rx="44" fill="#0d1117" fill-opacity=".80" stroke="${gold}" stroke-opacity=".85" stroke-width="3.5"/>
        <circle cx="-410" cy="0" r="10" fill="#ff2e4d"/>
        ${label(s,-292,0,30,white,white,1)}
        <path d="M-164 -22v44" stroke="#ffffff" stroke-opacity=".40" stroke-width="3"/>
        ${label(e.line,134,0,35,gold,gold,1.2)}`
    case 'cta_live':
      return `<rect x="-440" y="-76" width="880" height="160" rx="80" fill="${ink}" opacity=".55"/>
        <rect x="-444" y="-82" width="880" height="156" rx="78" fill="url(#livebtn)" stroke="${gold}" stroke-width="7"/>
        <circle cx="-350" cy="-4" r="62" fill="none" stroke="${gold}" stroke-width="5" stroke-dasharray="16 10"/>
        <circle cx="-350" cy="-4" r="49" fill="#ff1f4b" stroke="${white}" stroke-width="5"/>
        <circle cx="-376" cy="-24" r="9" fill="${gold}"/>
        ${label('点击',-346,-4,34,white,white,1)}
        <path d="M-312 18 L-284 29 L-296 36 L-285 52 L-296 59 L-307 43 L-315 54 Z" fill="${white}" stroke="${ink}" stroke-width="4" stroke-linejoin="round"/>
        ${label(s,48,-24,size||58,white,ink,10)}
        ${label(s,48,-24,size||58,white,white,1.5)}
        ${label(e.line||'1号链接 · 3大瓶166.7',48,38,36,gold,ink,7)}
        ${label(e.line||'1号链接 · 3大瓶166.7',48,38,36,gold,gold,1)}
        <path d="M372 -24 L398 -4 L372 16 M398 -24 L424 -4 L398 16" fill="none" stroke="${gold}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>`
    case 'strip':
      return `<rect x="-540" y="-${h/2}" width="1080" height="${h}" fill="#111318" fill-opacity=".88"/>`
    case 'science_frame':
      return `<rect x="-540" y="-960" width="1080" height="656" fill="url(#navytop)"/>
        <rect x="-540" y="304" width="1080" height="656" fill="url(#navybot)"/>
        ${e.accent?`${label(e.accent,0,-872,26,white,ink,5)}${label(e.accent,0,-872,26,white,white,0)}`:''}
        <g transform="skewX(-8)">
          ${label(s,0,-510,size||104,white,white,26)}
          ${label(s,0,-510,size||104,'#0b0c10','#0b0c10',3)}
          ${label(e.line,3,-382,size||104,'#0b0c10','#0b0c10',24)}
          ${label(e.line,0,-386,size||104,'url(#crimson)','#0b0c10',4)}
        </g>`
    case 'banner':
      return `<g transform="scale(${size/72}) skewX(-7)">
        ${label(s,2,-48,72,ink,ink,18)}
        ${label(s,0,-54,72,white,white,2)}
        ${label(e.line,3,49,91,ink,ink,21)}
        ${label(e.line,0,41,91,'url(#lemon)',gold,3)}
      </g>`
    case 'price':
    case 'blast':
      return `<g transform="rotate(${kind==='blast'?-8:-3})">
        ${burst(w*.47,h*.39,17,'url(#flare)')}
        ${label(s,8,11,size,'#16baf9','#159aff',58)}
        ${label(s,0,0,size,white,white,52)}
        ${label(s,0,0,size,white,'url(#citrus)',43)}
        ${label(s,0,0,size,white,'#130916',20)}
        ${label(s,0,0,size,white,white,4)}
      </g>`
    case 'pill':
      return `<rect x="-183" y="-48" width="370" height="110" rx="55" fill="${ink}"/>
        <rect x="-185" y="-55" width="370" height="105" rx="53" fill="${e.color||gold}" stroke="${white}" stroke-width="8"/>
        ${label(s,0,-7,65,ink,ink,1.8)}`
    case 'word':
      return `<g transform="rotate(${e.angle})">
        ${label(s,4,6,size,ink,ink,7)}
        ${label(s,0,0,size,e.inverse?ink:white,e.inverse?white:ink,e.inverse?9:2.5)}
      </g>`
    case 'arrow':
      return `<g transform="rotate(${e.angle||0})" stroke="#160f14" stroke-width="8" stroke-linejoin="round" fill="${gold}">
        <path d="M-109 25 L-38 -16 -55 -43 40 -41 1 45 -14 22 -85 65Z"/>
        <path d="M40 -82 l-25 -43 -21 11 33 38Z M72 -76 l15 -48 23 11 -25 43Z M94 -47 l40 -27 10 24 -46 15Z" stroke-width="4"/></g>`
    case 'basket':
      return `<g stroke-width="8" stroke="#ea7181">
        <path fill="#ffc5b7" d="M-130 -60H130L96 142Q0 164 -96 142Z"/>
        ${range(5).map(i=>`<path fill="none" d="M${-90+i*45} -60 L${-70+i*35} 145 M${-120+i*5} ${-30+i*34} h${240-i*10}"/>`).join('')}
        <ellipse cy="-63" rx="132" ry="32" fill="#da6989"/>
        <path fill="#73cfea" stroke="#4b9ab7" d="M-110 -70Q-82 -176 7 -105Q96 -160 121 -62Z"/>
        <rect x="-136" y="-82" width="272" height="47" rx="22" fill="#ffae68" stroke="#f59066"/>
        <path fill="#f18bd2" stroke="#ca66af" d="M-103 -5L-101 -93Q-94 -136 -13 -117L-29 1Z"/></g>`
    case 'flower':
      return range(8).map(i=>`<ellipse cy="-39" rx="31" ry="43" transform="rotate(${45*i})" fill="#ffdc56"/>`).join('')+
        '<circle r="38" fill="#ffb120"/><path d="M-17 1Q0 30 17 1" fill="none" stroke="#dd742b" stroke-width="6"/>'
    case 'laundry':
      return `<path d="M-500 -56 Q0 0 500 -56" fill="none" stroke="#975b84" stroke-width="6"/>
        ${['#ffda65','#5dd9ff','#ff9cb0','#fff0b0','#ffcc42','#ce89fc'].map((color,i)=>
          `<g transform="translate(${-390+i*156},${-28+19*Math.sin(i*.67)}) rotate(${i%2?7:-6})">
          <path d="M-26 0 Q0 37 26 0 L81 26 61 68 48 61 48 137H-48V61L-61 68 -81 26Z" fill="${color}" stroke="#fff" stroke-width="3"/>
          <path d="M-32 -12v28M32 -12v28" stroke="#99688c" stroke-width="12"/>
          <path d="M0 85Q-44 48 0 59Q44 48 0 85" fill="#fff"/></g>`).join('')}`
    case 'rays':
      return '<g transform="rotate(34)"><rect x="240" y="-1280" width="32" height="2200" fill="#8df7ff" opacity=".42"/><rect x="248" y="-1280" width="10" height="2200" fill="white" opacity=".87"/></g>'
    case 'glitter':
      return range(22).map(i=>`<ellipse transform="translate(${(i*907)%1000-500} ${(i*557)%1720-860}) rotate(${i*29})"
        rx="10" ry="26" fill="${['#d5ffb4','#82eeff','#ffd594','#ffabe5'][i%4]}" opacity=".66"/>`).join('')
    case 'haze':
      return `<rect x="-540" y="-960" width="1080" height="1920" fill="url(#haze)"/>
        ${range(43).map(i=>`<g transform="translate(${(i*613)%1050-520},${(i*723)%1870-930}) scale(${.35+(i%6)*.16})">
        ${i%3?'<path d="M0 -39L6 -6 33 0 6 6 0 39 -6 6 -33 0 -6 -6Z" fill="#fff" opacity=".76"/>':
          '<path d="M0 36C-94 -26 -21 -63 0 -27C21 -63 94 -26 0 36" fill="#ffadcd" opacity=".77"/>'}</g>`).join('')}`
    case 'tv_bars': {
      const top = ['#d8d8d8','#e5e520','#18e0e0','#20d420','#d820d8','#d82020','#2020d8']
      const mid = ['#2020d8','#141414','#d820d8','#141414','#18e0e0','#141414','#d8d8d8']
      const bot = ['#082448','#ffffff','#320868','#141414','#0b0b0b','#1c1c1c','#000000']
      const bw = 1080 / 7
      return top.map((c,i)=>`<rect x="${-540+i*bw}" y="-960" width="${bw+1}" height="1340" fill="${c}"/>`).join('')
        + mid.map((c,i)=>`<rect x="${-540+i*bw}" y="380" width="${bw+1}" height="170" fill="${c}"/>`).join('')
        + bot.map((c,i)=>`<rect x="${-540+i*bw}" y="550" width="${bw+1}" height="410" fill="${c}"/>`).join('')
        + range(24).map(i=>`<rect x="-540" y="${-940+i*80}" width="1080" height="6" fill="#000" opacity=".16"/>`).join('')
    }
    default: throw Error('Unknown overlay')
  }
}
function render(e) {
  const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${e.w}" height="${e.h}" font-family="${SANS}">
    <defs>
    <linearGradient id="lemon" x2="0" y2="1"><stop stop-color="#fff642"/><stop offset="1" stop-color="#ffc117"/></linearGradient>
    <linearGradient id="crimson" x2="0" y2="1"><stop offset="0" stop-color="#ff1a2b"/><stop offset=".58" stop-color="#ff4d5a"/><stop offset="1" stop-color="#ffeef0"/></linearGradient>
    <linearGradient id="navytop" x2="0" y2="1"><stop offset="0" stop-color="#2c3345"/><stop offset="1" stop-color="#0b132a"/></linearGradient>
    <linearGradient id="navybot" x2="0" y2="1"><stop offset="0" stop-color="#0b132a"/><stop offset="1" stop-color="#171d2b"/></linearGradient>
    <linearGradient id="citrus" x2="0" y2="1"><stop stop-color="#ff5209"/><stop offset="1" stop-color="#ffb817"/></linearGradient>
    <linearGradient id="livebtn" x2="1" y2="0"><stop stop-color="#c9183a"/><stop offset="1" stop-color="#ff5e2b"/></linearGradient>
    <radialGradient id="flare"><stop stop-color="#f52218"/><stop offset="1" stop-color="#fff841"/></radialGradient>
    <radialGradient id="haze"><stop stop-color="#ff88c3" stop-opacity=".08"/><stop offset="1" stop-color="#ff8ac7" stop-opacity=".43"/></radialGradient>
    </defs><g transform="translate(${e.w/2},${e.h/2})">${draw(e)}</g></svg>`
  return new Resvg(svg,{font:{defaultFontFamily:SANS}}).render().asPng()
}
JSON.parse(readFileSync(0,'utf8')).forEach((e,i)=>writeFileSync(i+'.png',render(e)))
