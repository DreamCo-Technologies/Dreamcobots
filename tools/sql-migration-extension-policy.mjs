// Only the reviewed optional pgvector migration may be deferred without distributed mode.
export function optionalCacheExtension(name, contents) {
  const marker = contents.match(/^--[ \t]*dreamco:requires-extension[ \t]+([a-z0-9_]+)[ \t]*$/im)?.[1];
  if (!marker) return null;
  if (name !== "20261226_buddy_semantic_cache_pgvector.sql" || marker !== "vector") {
    throw new Error(`Unreviewed optional migration extension: ${name}`);
  }
  return marker;
}

export function shouldSkipOptionalCacheMigration(available, distributedDsn) {
  if (available === true) return false;
  if (distributedDsn) throw new Error("Distributed cache requires the pgvector extension");
  return true;
}
