import type { LocalModel, ThinkingOption } from "../api";

/** 思考の選択値。"off" / "on"（レベルを持たないモデル）/ モデル固有のレベル名（"low" など） */
export type ReasoningChoice = string;

type ReasoningState = {
  availableModels: LocalModel[];
  activeModelPath: string | null;
  reasoningByModel: Record<string, ReasoningChoice>;
};

function activeReasoning(state: ReasoningState) {
  return state.availableModels.find((model) => model.path === state.activeModelPath)?.reasoning;
}

/** 思考をオフにできないモデルで「オフ」の代わりに使われる最も弱いレベル。オフにできるなら null */
export function getOffEffort(state: ReasoningState): string | null {
  const reasoning = activeReasoning(state);
  return reasoning && !reasoning.can_disable_thinking ? reasoning.efforts[0] ?? null : null;
}

/**
 * 使用中モデルで選べる値。レベルがないモデルは ["off", "on"]。
 * オフにできないモデルでは「オフ」が最も弱いレベルを兼ねる（バックエンドが置き換える）。
 */
export function getReasoningChoices(state: ReasoningState): ReasoningChoice[] {
  const reasoning = activeReasoning(state);
  if (!reasoning?.efforts.length) return ["off", "on"];
  return ["off", ...(reasoning.can_disable_thinking ? reasoning.efforts : reasoning.efforts.slice(1))];
}

/** 使用中モデルの現在の選択。未選択ならオフ */
export function getReasoningChoice(state: ReasoningState): ReasoningChoice {
  const saved = state.reasoningByModel[state.activeModelPath ?? ""];
  return saved && getReasoningChoices(state).includes(saved) ? saved : "off";
}

export function getThinkingOption(state: ReasoningState): ThinkingOption {
  const choice = getReasoningChoice(state);
  return { enabled: choice !== "off", effort: choice === "off" || choice === "on" ? null : choice };
}
