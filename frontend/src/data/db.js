import Dexie from "dexie";

export const offlineDb = new Dexie("song-ideas");

offlineDb.version(1).stores({
  samples: "id, song.id, triaged_at, created_at",
  songs: "id, title, created_at",
  tagCategories: "id, name, sort_order",
  metadata: "key",
});

const LAST_SYNC_KEY = "lastSuccessfulSync";

function validateRecord(storeName, record, index = null) {
  if (record?.id != null) return;

  console.error("IndexedDB record missing id", {
    store: storeName,
    index,
    record,
  });

  const location = index == null ? "" : ` at index ${index}`;

  throw new Error(
    `Cannot cache ${storeName}${location}: record is missing id`,
  );
}

function validateRecords(storeName, records) {
  console.log(
    `IndexedDB: validating ${records.length} ${storeName} records`,
  );

  records.forEach((record, index) => {
    validateRecord(storeName, record, index);
  });
}

export async function getMetadata(key) {
  return (await offlineDb.metadata.get(key))?.value ?? null;
}

export async function setMetadata(key, value) {
  await offlineDb.metadata.put({ key, value });
  return value;
}

export async function replaceLibrarySnapshot({
  samples,
  songs,
  tagCategories,
}) {
  validateRecords("samples", samples);
  validateRecords("songs", songs);
  validateRecords("tagCategories", tagCategories);

  const syncedAt = new Date().toISOString();

  await offlineDb.transaction(
    "rw",
    offlineDb.samples,
    offlineDb.songs,
    offlineDb.tagCategories,
    offlineDb.metadata,
    async () => {
      await Promise.all([
        offlineDb.samples.clear(),
        offlineDb.songs.clear(),
        offlineDb.tagCategories.clear(),
      ]);

      if (samples.length) {
        await offlineDb.samples.bulkPut(samples);
      }

      if (songs.length) {
        await offlineDb.songs.bulkPut(songs);
      }

      if (tagCategories.length) {
        await offlineDb.tagCategories.bulkPut(tagCategories);
      }

      await offlineDb.metadata.put({
        key: LAST_SYNC_KEY,
        value: syncedAt,
      });
    },
  );

  return syncedAt;
}

export async function replaceSamplesAndSongs({ samples, songs }) {
  validateRecords("samples", samples);
  validateRecords("songs", songs);

  const syncedAt = new Date().toISOString();

  await offlineDb.transaction(
    "rw",
    offlineDb.samples,
    offlineDb.songs,
    offlineDb.metadata,
    async () => {
      await Promise.all([
        offlineDb.samples.clear(),
        offlineDb.songs.clear(),
      ]);

      if (samples.length) {
        await offlineDb.samples.bulkPut(samples);
      }

      if (songs.length) {
        await offlineDb.songs.bulkPut(songs);
      }

      await offlineDb.metadata.put({
        key: LAST_SYNC_KEY,
        value: syncedAt,
      });
    },
  );

  return syncedAt;
}

export async function mergeSongSnapshot({
  song,
  samples,
  songs,
  tagCategories,
}) {
  validateRecord("songs", song);
  validateRecords("samples", samples);
  validateRecords("songs", songs);
  validateRecords("tagCategories", tagCategories);

  const syncedAt = new Date().toISOString();

  await offlineDb.transaction(
    "rw",
    offlineDb.samples,
    offlineDb.songs,
    offlineDb.tagCategories,
    offlineDb.metadata,
    async () => {
      if (songs.length) {
        await offlineDb.songs.bulkPut(songs);
      }

      await offlineDb.songs.put(song);

      if (samples.length) {
        await offlineDb.samples.bulkPut(samples);
      }

      if (tagCategories.length) {
        await offlineDb.tagCategories.bulkPut(tagCategories);
      }

      await offlineDb.metadata.put({
        key: LAST_SYNC_KEY,
        value: syncedAt,
      });
    },
  );

  return syncedAt;
}

export async function readLibrarySnapshot() {
  const [samples, songs, tagCategories, metadata] = await Promise.all([
    offlineDb.samples.toArray(),
    offlineDb.songs.toArray(),
    offlineDb.tagCategories.toArray(),
    offlineDb.metadata.get(LAST_SYNC_KEY),
  ]);

  return {
    samples,
    songs,
    tagCategories,
    lastSuccessfulSync: metadata?.value ?? null,
  };
}

export async function readSongSnapshot(songId) {
  const numericSongId = Number(songId);

  const [song, samples, songs, tagCategories, metadata] =
    await Promise.all([
      offlineDb.songs.get(numericSongId),
      offlineDb.samples.toArray(),
      offlineDb.songs.toArray(),
      offlineDb.tagCategories.toArray(),
      offlineDb.metadata.get(LAST_SYNC_KEY),
    ]);

  const songSamples = samples.filter(
    (sample) =>
      Number(sample.song?.id ?? sample.song_id) === numericSongId,
  );

  return {
    song: song ?? null,
    samples: songSamples,
    songs,
    tagCategories,
    lastSuccessfulSync: metadata?.value ?? null,
  };
}

export async function hasCachedLibrary() {
  const [sampleCount, songCount, categoryCount] = await Promise.all([
    offlineDb.samples.count(),
    offlineDb.songs.count(),
    offlineDb.tagCategories.count(),
  ]);

  return sampleCount > 0 || songCount > 0 || categoryCount > 0;
}

export async function clearOfflineLibrary() {
  await offlineDb.delete();
  await offlineDb.open();
}