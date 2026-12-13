// 控制台构建范围：默认 full（完整控制台，8088 使用）；
// divination 只保留排盘三件套，供 8080 独立入口使用（npm run build:divination）。
const scope = (import.meta.env as Record<string, string | undefined>).VITE_CONSOLE_SCOPE

export const IS_DIVINATION_SCOPE = scope === 'divination'

/** 精简入口保留的导航 id（顺序即侧栏顺序） */
export const DIVINATION_NAV_IDS = ['qimen', 'bazi', 'wuxing', 'divination']

/** divination 构建的落地页 */
export const DIVINATION_ENTRY = '/qimen'
