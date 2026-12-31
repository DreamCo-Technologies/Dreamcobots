import { z } from "zod";
import {
  insertAutonomousTaskSchema,
  insertBotProfileSchema,
  type Conversation,
  type Message,
  type ConversationTurn,
  type BotProfile,
  type AutonomousTask,
  type TaskRun,
  type EmpireSetting,
  type EmpireOverview,
} from "./schema";

export const errorSchemas = {
  validation: z.object({
    message: z.string(),
    field: z.string().optional(),
  }),
  notFound: z.object({
    message: z.string(),
  }),
  internal: z.object({
    message: z.string(),
  }),
  conflict: z.object({
    message: z.string(),
    code: z.string(),
    turnId: z.number().optional(),
  }),
};

export const api = {
  bots: {
    list: {
      method: "GET" as const,
      path: "/api/bots" as const,
      responses: {
        200: z.array(z.custom<BotProfile>()),
      },
    },
    get: {
      method: "GET" as const,
      path: "/api/bots/:id" as const,
      responses: {
        200: z.custom<BotProfile>(),
        404: errorSchemas.notFound,
      },
    },
    byDivision: {
      method: "GET" as const,
      path: "/api/bots/division/:division" as const,
      responses: {
        200: z.array(z.custom<BotProfile>()),
      },
    },
    create: {
      method: "POST" as const,
      path: "/api/bots" as const,
      input: insertBotProfileSchema,
      responses: {
        201: z.custom<BotProfile>(),
        400: errorSchemas.validation,
      },
    },
    update: {
      method: "PUT" as const,
      path: "/api/bots/:id" as const,
      input: insertBotProfileSchema.partial(),
      responses: {
        200: z.custom<BotProfile>(),
        400: errorSchemas.validation,
        404: errorSchemas.notFound,
      },
    },
    setDefault: {
      method: "POST" as const,
      path: "/api/bots/:id/default" as const,
      responses: {
        200: z.custom<BotProfile>(),
        404: errorSchemas.notFound,
      },
    },
  },
  conversations: {
    list: {
      method: "GET" as const,
      path: "/api/conversations" as const,
      responses: {
        200: z.array(z.custom<Omit<Conversation, "ownerId">>()),
      },
    },
    get: {
      method: "GET" as const,
      path: "/api/conversations/:id" as const,
      responses: {
        200: z.object({
          conversation: z.custom<Omit<Conversation, "ownerId">>(),
          messages: z.array(z.custom<Message>()),
        }),
        404: errorSchemas.notFound,
      },
    },
    create: {
      method: "POST" as const,
      path: "/api/conversations" as const,
      input: z
        .object({
          title: z.string().min(1).max(140).optional(),
        })
        .optional(),
      responses: {
        201: z.custom<Omit<Conversation, "ownerId">>(),
        400: errorSchemas.validation,
      },
    },
    delete: {
      method: "DELETE" as const,
      path: "/api/conversations/:id" as const,
      responses: {
        204: z.void(),
        404: errorSchemas.notFound,
      },
    },
    createMessage: {
      method: "POST" as const,
      path: "/api/conversations/:id/messages" as const,
      input: z.object({
        content: z.string().min(1).max(8000),
        botSlug: z.string().optional(),
      }),
      responses: {
        201: z.object({
          message: z.custom<Message>(),
          assistantMessage: z.custom<Message>(),
          turnId: z.number(),
        }),
        400: errorSchemas.validation,
        200: z.object({ message: z.custom<Message>(), assistantMessage: z.custom<Message>(), turnId: z.number() }),
        202: z.object({ turnId: z.number(), status: z.literal("processing") }),
        404: errorSchemas.notFound,
        409: errorSchemas.conflict,
      },
    },
    turnStatus: {
      method: "GET" as const,
      path: "/api/conversations/:id/turns/:turnId" as const,
      responses: {
        200: z.object({
          turn: z.custom<Omit<ConversationTurn, "ownerId" | "idempotencyKey" | "requestHash">>(),
          userMessage: z.custom<Message>().nullable(),
          assistantMessage: z.custom<Message>().nullable(),
        }),
        404: errorSchemas.notFound,
      },
    },
    stream: {
      method: "POST" as const,
      path: "/api/conversations/:id/stream" as const,
      input: z.object({
        content: z.string().min(1).max(8000),
        botSlug: z.string().optional(),
        mode: z.enum(["plan", "build", "execute", "teach"]).optional(),
      }),
      responses: {
        200: z.unknown(),
        202: z.object({ turnId: z.number(), status: z.literal("processing") }),
        400: errorSchemas.validation,
        404: errorSchemas.notFound,
        409: errorSchemas.conflict,
      },
    },
  },
  tasks: {
    list: {
      method: "GET" as const,
      path: "/api/tasks" as const,
      responses: {
        200: z.array(z.custom<AutonomousTask>()),
      },
    },
    create: {
      method: "POST" as const,
      path: "/api/tasks" as const,
      input: insertAutonomousTaskSchema.extend({
        status: z.string().optional(),
        priority: z.coerce.number().int().min(1).max(5).optional(),
        autonomyMode: z.string().optional(),
        division: z.string().optional(),
        assignedBotId: z.coerce.number().int().optional(),
      }),
      responses: {
        201: z.custom<AutonomousTask>(),
        400: errorSchemas.validation,
      },
    },
    update: {
      method: "PUT" as const,
      path: "/api/tasks/:id" as const,
      input: insertAutonomousTaskSchema
        .partial()
        .extend({
          status: z.string().optional(),
          priority: z.coerce.number().int().min(1).max(5).optional(),
          autonomyMode: z.string().optional(),
        }),
      responses: {
        200: z.custom<AutonomousTask>(),
        400: errorSchemas.validation,
        404: errorSchemas.notFound,
      },
    },
    delete: {
      method: "DELETE" as const,
      path: "/api/tasks/:id" as const,
      responses: {
        204: z.void(),
        404: errorSchemas.notFound,
      },
    },
    run: {
      method: "POST" as const,
      path: "/api/tasks/:id/run" as const,
      input: z
        .object({
          dryRun: z.boolean().optional(),
        })
        .optional(),
      responses: {
        201: z.custom<TaskRun>(),
        404: errorSchemas.notFound,
      },
    },
    runs: {
      method: "GET" as const,
      path: "/api/tasks/:id/runs" as const,
      responses: {
        200: z.array(z.custom<TaskRun>()),
        404: errorSchemas.notFound,
      },
    },
  },
  empire: {
    overview: {
      method: "GET" as const,
      path: "/api/empire/overview" as const,
      responses: {
        200: z.custom<EmpireOverview>(),
      },
    },
    settings: {
      get: {
        method: "GET" as const,
        path: "/api/empire/settings/:key" as const,
        responses: {
          200: z.custom<EmpireSetting>(),
          404: errorSchemas.notFound,
        },
      },
      set: {
        method: "PUT" as const,
        path: "/api/empire/settings/:key" as const,
        input: z.object({ value: z.unknown() }),
        responses: {
          200: z.custom<EmpireSetting>(),
        },
      },
    },
    divisions: {
      method: "GET" as const,
      path: "/api/empire/divisions" as const,
      responses: {
        200: z.array(z.object({
          division: z.string(),
          count: z.number(),
        })),
      },
    },
  },
};

export function buildUrl(
  path: string,
  params?: Record<string, string | number>
): string {
  let url = path;
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      url = url.replace(`:${key}`, String(value));
    }
  }
  return url;
}

export const streams = {
  chat: {
    input: api.conversations.stream.input,
    chunk: z.object({
      type: z.enum(["delta", "done", "error"]),
      content: z.string().optional(),
      conversationId: z.number().optional(),
      messageId: z.number().optional(),
      turnId: z.number().optional(),
      error: z.string().optional(),
    }),
  },
};

export type BotProfileResponse = z.infer<typeof api.bots.list.responses[200]>[number];
export type BotsListResponse = z.infer<typeof api.bots.list.responses[200]>;

export type ConversationsListResponse = z.infer<
  typeof api.conversations.list.responses[200]
>;
export type ConversationGetResponse = z.infer<
  typeof api.conversations.get.responses[200]
>;

export type CreateMessageInput = z.infer<typeof api.conversations.createMessage.input>;
export type CreateMessageResponse = z.infer<
  typeof api.conversations.createMessage.responses[201]
>;

export type AutonomousTasksListResponse = z.infer<typeof api.tasks.list.responses[200]>;
export type TaskRunResponse = z.infer<typeof api.tasks.run.responses[201]>;

export type ValidationError = z.infer<typeof errorSchemas.validation>;
export type NotFoundError = z.infer<typeof errorSchemas.notFound>;
export type InternalError = z.infer<typeof errorSchemas.internal>;
