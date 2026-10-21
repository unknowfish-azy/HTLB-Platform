import { useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

/**
 * 登录页（/login）· 寒窑赋古风
 *
 * 对接 RuoYi Shiro 会话登录：POST /api/login（表单参数）+ 图片验证码
 * （GET /api/captcha/captchaImage?type=math，JPEG 流，点击刷新）。
 *
 * 视觉：宣纸底色上铺吕蒙正《寒窑赋》全文竖排毛笔字长卷（行楷），
 * 按竖书规矩自然折列、自右向左排布；双层视差墨色缓动做「展卷」动效；
 * 纸面叠宣纸纤维纹理与四角晕染，左下题记并钤朱砂印。纯装饰、不影响交互。
 */

// 《寒窑赋》全文（段间以两个全角空格承接竖排折列）
const HANYAO_FU =
  '天有不测风云，人有旦夕祸福。蜈蚣百足，行不及蛇；雄鸡两翼，飞不过鸦。' +
  '马有千里之程，无骑不能自往；人有冲天之志，非运不能自通。　　' +
  '盖闻：人生在世，富贵不能淫，贫贱不能移。文章盖世，孔子厄于陈邦；武略超群，太公钓于渭水。' +
  '颜渊命短，殊非凶恶之徒；盗跖年长，岂是善良之辈。尧帝明圣，却生不肖之儿；瞽叟愚顽，反生大孝之子。' +
  '张良原是布衣，萧何称谓县吏。晏子身无五尺，封作齐国宰相；孔明卧居草庐，能作蜀汉军师。' +
  '楚霸虽雄，败于乌江自刎；汉王虽弱，竟有万里江山。李广有射虎之威，到老无封；冯唐有乘龙之才，一生不遇。' +
  '韩信未遇之时，无一日三餐，及至遇行，腰悬三尺玉印，一旦时衰，死于阴人之手。　　' +
  '有先贫而后富，有老壮而少衰。满腹文章，白发竟然不中；才疏学浅，少年及第登科。' +
  '深院宫娥，运退反为妓妾；风流妓女，时来配作夫人。青春美女，却招愚蠢之夫；俊秀郎君，反配粗丑之妇。' +
  '蛟龙未遇，潜水于鱼鳖之间；君子失时，拱手于小人之下。' +
  '衣服虽破，常存仪礼之容；面带忧愁，每抱怀安之量。时遭不遇，只宜安贫守份；心若不欺，必然扬眉吐气。' +
  '初贫君子，天然骨骼生成；乍富小人，不脱贫寒肌体。　　' +
  '天不得时，日月无光；地不得时，草木不生；水不得时，风浪不平；人不得时，利运不通。' +
  '注福注禄，命里已安排定，富贵谁不欲？人若不依根基八字，岂能为卿为相？　　' +
  '吾昔寓居洛阳，朝求僧餐，暮宿破窑，思衣不可遮其体，思食不可济其饥，上人憎，下人厌，' +
  '人道我贱，非我不弃也。今居朝堂，官至极品，位置三公，身虽鞠躬于一人之下，而列职于万人之上，' +
  '有挞百僚之杖，有斩鄙吝之剑，思衣而有罗锦千箱，思食而有珍馐百味，出则壮士执鞭，入则佳人捧觞，' +
  '上人宠，下人拥，人道我贵，非我之能也，此乃时也、运也、命也。　　' +
  '嗟呼！人生在世，富贵不可尽用，贫贱不可自欺，听由天地循环，周而复始焉。'

const KAI_FONT = "'STXingkai','STKaiti','KaiTi','STSong',serif"

/* 宣纸纤维：feTurbulence 生成无缝噪点，以 multiply 叠出纸纹 */
const FIBER =
  "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E" +
  "%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/%3E" +
  "%3CfeColorMatrix type='saturate' values='0'/%3E" +
  "%3CfeComponentTransfer%3E%3CfeFuncA type='linear' slope='0.055'/%3E%3C/feComponentTransfer%3E%3C/filter%3E" +
  "%3Crect width='180' height='180' filter='url(%23n)'/%3E%3C/svg%3E\")"

const CSS = `
.hy-kai{font-family:${KAI_FONT}}
.hy-paper{background:radial-gradient(130% 110% at 50% -10%,#fbf7ec 0%,#f3ecd9 55%,#e7dcc2 100%)}
.hy-fiber{background-image:${FIBER};mix-blend-mode:multiply}
.hy-vignette{background:radial-gradient(125% 95% at 50% 42%,rgba(0,0,0,0) 58%,rgba(112,88,50,.12) 100%)}
.hy-rule{background:linear-gradient(90deg,rgba(122,96,52,0) 0%,rgba(122,96,52,.35) 18%,rgba(122,96,52,.35) 82%,rgba(122,96,52,0) 100%)}

/* 长卷：四份全文同宽拼接，位移一份宽度即无缝循环。
   width:max-content 让 translateX 的百分比基准落在内容本身（卷宽），
   否则收缩到视口宽度后循环处会跳变。row-reverse 使首列贴右缘——竖书自右向左。 */
.hy-strip{position:absolute;top:0;bottom:0;right:0;width:max-content;display:flex;
  flex-direction:row-reverse;will-change:transform}
.hy-strip-far{animation:hy-drift 420s linear infinite;
  filter:blur(2px);color:rgba(70,52,32,.075)}
.hy-strip-near{animation:hy-drift 210s linear infinite;color:rgba(70,52,32,.13)}
@keyframes hy-drift{from{transform:translateX(0)}to{transform:translateX(25%)}}
.hy-tile{height:100%;flex:none;writing-mode:vertical-rl;
  font-family:${KAI_FONT};font-size:clamp(14px,2.5vh,20px);
  letter-spacing:.24em;line-height:2.05}
.hy-seal{writing-mode:vertical-rl;font-family:${KAI_FONT};letter-spacing:.1em;
  color:#f8f1de}
@media (prefers-reduced-motion:reduce){.hy-strip{animation:none}}
@media (max-width:640px){
  .hy-tile{font-size:13px;letter-spacing:.18em;line-height:2.5}
  .hy-strip-far{display:none}
}
`

/** 朱文名印：右列「吕蒙」、左列「正印」（传统印读序右上→右下→左上→左下） */
function SealMark({ size = 44 }: { size?: number }) {
  const col = 'flex flex-col items-center justify-center gap-[3px] leading-none'
  return (
    <div
      className="flex rotate-[-2.5deg] items-center justify-center gap-[5px] rounded-[3px] bg-[#a63226]/90 shadow-[inset_0_0_0_1.5px_rgba(253,244,220,.28),0_1px_6px_rgba(150,40,30,.25)]"
      style={{ width: size, height: size, fontFamily: KAI_FONT }}
    >
      <div className={col} style={{ fontSize: size * 0.27 }}>
        <span>正</span>
        <span>印</span>
      </div>
      <div className={col} style={{ fontSize: size * 0.27 }}>
        <span>吕</span>
        <span>蒙</span>
      </div>
    </div>
  )
}

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation() as { state?: { from?: string } }

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [rememberMe, setRememberMe] = useState(true)
  const [captchaTs, setCaptchaTs] = useState(() => Date.now())
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const refreshCaptcha = () => {
    setCode('')
    setCaptchaTs(Date.now())
  }

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (busy) return
    setError('')
    if (!username.trim() || !password || !code.trim()) {
      setError('请填写用户名、密码和验证码')
      return
    }
    setBusy(true)
    try {
      await login(username.trim(), password, code.trim(), rememberMe)
      navigate(location.state?.from ?? '/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : '登录失败')
      refreshCaptcha()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="hy-paper relative min-h-screen overflow-hidden px-4">
      <style>{CSS}</style>

      {/* 《寒窑赋》长卷：远层淡墨晕影（视差）+ 近层正文，自右向左展卷 */}
      <div aria-hidden="true" className="absolute inset-0 overflow-hidden">
        <div className="hy-strip hy-strip-far">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="hy-tile">{HANYAO_FU}</div>
          ))}
        </div>
        <div className="hy-strip hy-strip-near">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="hy-tile">{HANYAO_FU}</div>
          ))}
        </div>
      </div>

      {/* 宣纸纤维 · 四角晕染 · 天头地脚 */}
      <div aria-hidden="true" className="hy-fiber absolute inset-0" />
      <div aria-hidden="true" className="hy-vignette absolute inset-0" />
      <div aria-hidden="true" className="hy-rule absolute top-6 right-8 left-8 h-px" />
      <div aria-hidden="true" className="hy-rule absolute right-8 bottom-6 left-8 h-px" />

      {/* 左下题记与名印（竖排收尾处） */}
      <div aria-hidden="true" className="absolute bottom-12 left-10 hidden flex-col items-center gap-3 md:flex">
        <span
          className="hy-kai text-[13px] tracking-[.2em] text-[#6b5a42]/55"
          style={{ writingMode: 'vertical-rl' }}
        >
          时也 · 运也 · 命也
        </span>
        <SealMark />
      </div>

      {/* 登录主体 */}
      <div className="relative z-10 flex min-h-screen items-center justify-center">
        <div className="w-full max-w-sm">
          <div className="mb-6 text-center">
            <p className="hy-kai mb-1 text-[16px] tracking-[.35em] text-[#6b5a42]">
              天有不测风云 · 人有旦夕祸福
            </p>
            <h1 className="text-2xl font-bold tracking-tight text-[#2f2a22]">HTLB Console</h1>
            <p className="mt-1 text-[13px] text-[#8a7a5f]">高性价比人生工具台 · 免登录直接使用</p>
          </div>

          <button
            type="button"
            className="ht-btn ht-btn-primary mb-3 w-full justify-center"
            onClick={() => navigate(location.state?.from ?? '/', { replace: true })}
          >
            免登录，直接进入 →
          </button>

          <form
            className="relative flex flex-col gap-4 rounded-lg border border-[#ddd2b8] bg-[#fdfaf1]/95 p-6 shadow-[0_12px_40px_rgba(120,100,60,.18)] backdrop-blur-sm"
            onSubmit={submit}
          >
            {/* 朱文印章 */}
            <span
              aria-hidden="true"
              className="hy-kai absolute top-4 right-4 flex h-9 w-9 rotate-[-4deg] items-center justify-center rounded-[3px] bg-[#b03a2e]/90 text-[13px] leading-none text-[#fdf8ec] shadow-sm"
              style={{ writingMode: 'vertical-rl', letterSpacing: '.1em' }}
            >
              寒窑
            </span>
            <div className="hy-kai text-center text-[15px] tracking-[.3em] text-[#6b5a42]">
              时也 · 运也 · 命也
            </div>

            <div>
              <label className="ht-muted mb-1 block" htmlFor="login-username">
                用户名
              </label>
              <input
                id="login-username"
                className="ht-input"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                placeholder="用户名"
              />
            </div>
            <div>
              <label className="ht-muted mb-1 block" htmlFor="login-password">
                密码
              </label>
              <input
                id="login-password"
                type="password"
                className="ht-input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                placeholder="密码"
              />
            </div>
            <div>
              <label className="ht-muted mb-1 block" htmlFor="login-code">
                验证码
              </label>
              <div className="flex gap-2">
                <input
                  id="login-code"
                  className="ht-input flex-1"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="计算结果"
                  maxLength={6}
                />
                <img
                  src={`/api/captcha/captchaImage?type=math&ts=${captchaTs}`}
                  alt="验证码"
                  title="点击刷新"
                  className="h-9 cursor-pointer rounded-md border border-border/60 bg-white"
                  onClick={refreshCaptcha}
                />
              </div>
            </div>
            <label className="flex cursor-pointer items-center gap-2 text-[13px] text-muted-foreground">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              记住我（30 天免登录）
            </label>
            {error && <p className="text-[13px] text-red-600">{error}</p>}
            <button type="submit" className="ht-btn ht-btn-ghost w-full justify-center" disabled={busy}>
              {busy ? '登录中…' : '账号登录（管理后台身份，可选）'}
            </button>
          </form>

          <p className="mt-4 text-center text-[12px] text-[#8a7a5f]">
            本站内容不构成医疗/法律/投资建议
          </p>
        </div>
      </div>
    </div>
  )
}
