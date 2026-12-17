const KAI = process.env.VRE_FONT_KAI || 'KaiTi'
// All sticker artwork uses a 72 px em, centred on the overlay's anchor.
const ink = '#201422'
function gradient(id, top, bottom) {
  return `<linearGradient id="${id}" x2="0" y2="1">
    <stop stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/></linearGradient>`
}
function spark(x, y, scale) {
  return `<g transform="translate(${x} ${y}) scale(${scale})">
    <path d="M0 -32Q3 -4 24 0Q4 3 0 32Q-4 3 -24 0Q-3 -4 0 -32Z"
      fill="#ffdf32" stroke="#381920" stroke-width="5" stroke-linejoin="round"/>
    <path d="M0 -17L4 0 0 17 -4 0Z" fill="white"/></g>`
}
function bubble(r, type) {
  const d = `M${-r+58} -63 Q0 -69 ${r-52} -62 C${r+20} -59 ${r+20} 43 ${r-50} 45
    L${r*.64} 47 q-2 18 13 35 q-36 -10 -54 -34 Q0 51 ${-r+50} 44
    C${-r-22} 39 ${-r-15} -60 ${-r+58} -63Z`
  return `${gradient('cream','#fffef6','#fff0b6')}
    <path d="${d}" transform="translate(4 6)" fill="${ink}" opacity=".55"/>
    <path d="${d}" fill="url(#cream)" stroke="#171218" stroke-width="8" stroke-linejoin="round"/>
    <path d="M${-r+8} -39l-29 -13m42 -1l-14 -25" stroke="${ink}" stroke-width="15" stroke-linecap="round"/>
    <path d="M${-r+8} -39l-29 -13m42 -1l-14 -25" stroke="#ffce25" stroke-width="7" stroke-linecap="round"/>
    ${type(0,-10,ink,ink,2)}`
}
function headline(r, type) {
  const brown = '#371321'
  return `${gradient('sun','#fff878','#ff8a04')}
    <g transform="skewX(-9) scale(1.12)">
      ${type(5,8,brown,brown,21)}
      ${type(2,2,'#ab3f14',brown,19)}
      ${type(0,-5,'white','white',15)}
      ${type(0,-5,brown,brown,9)}
      ${type(0,-5,'url(#sun)','url(#sun)',2)}
    </g>
    ${spark(-r-12,-35,1)}${spark(-r-26,20,.56)}
    ${spark(r+20,-38,.64)}${spark(r+7,24,1.03)}`
}
function stamp(r, type) {
  return `${gradient('seal','#fb3135','#b00020')}
    <rect x="${-r}" y="-55" width="${2*r}" height="120" rx="17" fill="#640b23"/>
    <rect x="${-r}" y="-61" width="${2*r}" height="120" rx="17" fill="url(#seal)" stroke="white" stroke-width="5"/>
    <rect x="${10-r}" y="-51" width="${2*r-20}" height="100" rx="10" fill="none" stroke="#ffdbbe" stroke-width="3"/>
    <g transform="translate(${-r+9} -14) rotate(-11)">
      <path d="M-28 -42H28L23 42H-24Z" fill="#ffdf49" stroke="#770c26" stroke-width="5"/>
      <path d="M-9 -30H9L5 8H-5Z" fill="#b00020"/><circle cy="23" r="7" fill="#b00020"/>
    </g>${type(10,3,'#850e20','#850e20',4)}${type(8,-2,'white','white',2)}`
}
function memo(r, type) {
  return `${gradient('paper','#fff9dc','#ffe6bd')}
    <g transform="translate(0 8)">
      <rect x="${4-r}" y="-48" width="${2*r}" height="113" rx="16" fill="#532133" opacity=".37"/>
      <path d="M${18-r} -55H${r-17}q17 0 17 17V24l-33 33H${18-r}q-18 0 -18 -18V-37q0 -18 18 -18"
        fill="url(#paper)" stroke="#ae6e52" stroke-width="3"/>
      <path d="M${r-33} 57v-20q0 -13 13 -13h20Z" fill="#eeaa80"/>
      <path d="M${36-r} 31Q0 24 ${r-42} 32" stroke="#ffaca4" stroke-width="12" fill="none"/>
      <g transform="translate(0 -56) rotate(5)" opacity=".84">
        <path d="M-79 -16H79l-6 8 6 8 -6 8 6 8H-79l6 -8 -6 -8 6 -8Z" fill="#ff8296"/>
        <path d="M-67 0H68" stroke="white" stroke-width="6" stroke-linecap="round" stroke-dasharray="1 16"/>
      </g>
      <g font-family="${KAI}">${type(0,2,'#482b27','#482b27',3)}</g>
    </g>`
}
function neon(r, type) {
  return `<g transform="skewX(-13)">
    <rect x="${-r}" y="-54" width="${2*r}" height="108" rx="28" fill="#080c19" fill-opacity=".9"
      stroke="#65ffe4" stroke-width="2"/>
    <rect x="${12-r}" y="-44" width="16" height="88" rx="8" fill="#53ffdc"/>
    <path d="M${r-41} -16l14 16 -14 16m16 -32l14 16 -14 16" stroke="#53ffdc" stroke-width="6" fill="none"/>
    ${type(-4,-2,'#daff36','#daff36',1.8)}</g>`
}
export function callout(e, label) {
  const {text, w, h, size=72, variant='ribbon_pink'} = e
  if (variant === 'ribbon_pink') {
    return `<g transform="rotate(${e.angle??-5}) skewX(-9)" font-family="${KAI}">
      <path d="M${-w*.4} 28Q0 6 ${w*.41} 24L${w*.36} 47Q0 27 ${-w*.42} 54Z" fill="#ff5075"/>
      ${label(text,2,4,size,'#150f1e','#150f1e',17)}
      ${label(text,0,0,size,e.color||'#fff698','white',2)}</g>`
  }
  const styles = {
    bubble_talk: [bubble, 46, 3], variety_3d: [headline, 12, 4],
    stamp_alert: [stamp, 48, 5], memo_tape: [memo, 40, 3], bar_neon: [neon, 60, 2]
  }
  if (!Object.hasOwn(styles, variant)) throw Error('Unknown callout variant')
  const [draw, pad, tilt] = styles[variant]
  const half = Array.from(text).reduce((n,c)=>n+(/[0-9]/.test(c)?23:c==='.'?11:36),0)
  const r = half*(draw===headline?1.12:1)+pad
  const angle = Math.max(-tilt,Math.min(tilt,e.angle??-tilt))
  const scale = Math.min(size/72,w/(2*r+120),h/(172+2*r*Math.abs(angle)*Math.PI/180))
  const offset = /[！？]$/.test(text) ? 15 : 0
  const type = (x,y,...paint)=>label(text,x+offset,y,72,...paint)
  return `<g transform="rotate(${angle}) scale(${scale})">${draw(r,type)}</g>`
}
