import OpenAI from "openai";

export function getOpenAIProviderConfig() {
  return {
    apiKey:
      process.env.AI_INTEGRATIONS_OPENAI_API_KEY ||
      process.env.OPENAI_API_KEY ||
      process.env.OPENAI_ADMIN_KEY ||
      (process.env.DREAMCO_RUNTIME_SMOKE === "1" ? process.env.DREAMCO_RUNTIME_SMOKE_KEY : undefined),
    baseURL: process.env.AI_INTEGRATIONS_OPENAI_BASE_URL,
  };
}

export function createOpenAIProviderClient() {
  return new OpenAI(getOpenAIProviderConfig());
}
