/**
 * 《寒窑赋》全文背景层（吕蒙正）
 *
 * 以一幅竖排右起的书法作品形式铺满视口作全局背景：华文行楷毛笔字、密排古书页、
 * 右上题名起首，左下落款并钤朱砂名印。纯装饰层：极淡墨色、不响应鼠标、不参与选择。
 * 挂在 App 布局 <main> 内，fixed + 负 z-index 垫在内容之下、根背景之上。
 */

const BODY = `天有不测风云，人有旦夕祸福。蜈蚣百足，行不及蛇；雄鸡两翼，飞不过鸦。马有千里之程，无骑不能自往；人有冲天之志，非运不能自通。
盖闻：人生在世，富贵不能淫，贫贱不能移。文章盖世，孔子厄于陈邦；武略超群，太公钓于渭水。颜渊命短，殊非凶恶之徒；盗跖年长，岂是善良之辈。尧帝明圣，却生不肖之儿；瞽叟愚顽，反生大孝之子。张良原是布衣，萧何称谓县吏。晏子身无五尺，封作齐国宰相；孔明卧居草庐，能作蜀汉军师。楚霸虽雄，败于乌江自刎；汉王虽弱，竟有万里江山。李广有射虎之威，到老无封；冯唐有乘龙之才，一生不遇。韩信未遇之时，无一日三餐，及至遇行，腰悬三尺玉印，一旦时衰，死于阴人之手。
有先贫而后富，有老壮而少衰。满腹文章，白发竟然不中；才疏学浅，少年及第登科。深院宫娥，运退反为妓妾；风流妓女，时来配作夫人。
青春美女，却招愚蠢之夫；俊秀郎君，反配粗丑之妇。蛟龙未遇，潜水于鱼鳖之间；君子失时，拱手于小人之下。衣服虽破，常存仪礼之容；面带忧愁，每抱怀安之量。时遭不遇，只宜安贫守份；心若不欺，必然扬眉吐气。初贫君子，天然骨骼生成；乍富小人，不脱贫寒肌体。
天不得时，日月无光；地不得时，草木不生；水不得时，风浪不平；人不得时，利运不通。注福注禄，命里已安排定，富贵谁不欲？人若不依根基八字，岂能为卿为相？
吾昔寓居洛阳，朝求僧餐，暮宿破窑，思衣不可遮其体，思食不可济其饥，上人憎，下人厌，人道我贱，非我不弃也。今居朝堂，官至极品，位置三公，身虽鞠躬于一人之下，而列职于万人之上，有挞百僚之杖，有斩鄙吝之剑，思衣而有罗锦千箱，思食而有珍馐百味，出则壮士执鞭，入则佳人捧觞，上人宠，下人拥，人道我贵，非我之能也，此乃时也、运也、命也。
嗟呼！人生在世，富贵不可尽用，贫贱不可自欺，听由天地循环，周而复始焉。`

/** 重复若干遍铺满超宽/高分屏（滚动容器裁掉多余的） */
const TILE = Array.from({ length: 4 }, () => BODY).join('\n')

/** 朱文名印「吕蒙正印」：右列吕蒙、左列正印（传统印读序：右上→右下→左上→左下） */
function SealMark() {
  const col = 'flex flex-col gap-[3px] text-[13px] leading-none'
  return (
    <div
      className="flex h-11 w-11 rotate-[-2deg] items-center justify-center gap-[4px] rounded-[3px] bg-[#a63226]/85 shadow-[inset_0_0_0_1.5px_rgba(255,255,255,0.22)]"
      style={{ fontFamily: '"KaiTi", "楷体", "STKaiti", serif' }}
    >
      <div className={col}>
        <span>正</span>
        <span>印</span>
      </div>
      <div className={col}>
        <span>吕</span>
        <span>蒙</span>
      </div>
    </div>
  )
}

export default function HanYaoFuBg() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      {/* 竖排右起：块级子元素按题名→作者→正文自然向左排布成列 */}
      <div className="ht-brush h-full w-full [writing-mode:vertical-rl]">
        <div className="h-full pt-[6vh] pr-[3vw] pl-[2vh] text-[24px] tracking-[0.35em] text-foreground/[0.16] dark:text-foreground/[0.11]">
          寒窑赋
        </div>
        <div className="h-full pt-[8vh] text-[12px] tracking-[0.25em] text-foreground/[0.11] dark:text-foreground/[0.08]">
          宋 · 吕蒙正
        </div>
        <div className="h-full pt-[6vh] pr-[1vw] text-[14px] leading-[1.1] tracking-[0.02em] text-foreground/[0.09] dark:text-foreground/[0.06]">
          {TILE}
        </div>
      </div>

      {/* 左下落款 + 印章（竖排文字的收尾位置） */}
      <div className="absolute bottom-10 left-8 flex flex-col items-center gap-2.5">
        <span className="ht-brush text-[12px] tracking-[0.2em] text-foreground/25 [writing-mode:vertical-rl] dark:text-foreground/20">
          时也 · 运也 · 命也
        </span>
        <SealMark />
      </div>
    </div>
  )
}
