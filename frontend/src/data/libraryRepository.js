import { samplesRepository } from "./samplesRepository";
import { songsRepository } from "./songsRepository";
import { tagsRepository } from "./tagsRepository";

export const libraryRepository = {
  async load({ signal } = {}) {
    const [samples, tagCategories, songs] = await Promise.all([
      samplesRepository.list({ signal }),
      tagsRepository.listActive({ signal }),
      songsRepository.list({ signal }),
    ]);
    return { samples, tagCategories, songs };
  },

  async refreshSamplesAndSongs({ signal } = {}) {
    const [samples, songs] = await Promise.all([
      samplesRepository.list({ signal }),
      songsRepository.list({ signal }),
    ]);
    return { samples, songs };
  },

  async loadSong(songId, { purpose = null, signal } = {}) {
    const [detail, candidates, tagCategories, songs] = await Promise.all([
      songsRepository.get(songId, { signal }),
      songsRepository.candidates(songId, { purpose, signal }),
      tagsRepository.listActive({ signal }),
      songsRepository.list({ signal }),
    ]);
    return {
      song: detail.song,
      samples: detail.samples,
      candidateSamples: candidates.samples,
      tagCategories,
      songs,
    };
  },
};
