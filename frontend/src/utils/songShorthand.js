export const SONG_SHORTHAND_PREFERENCE_KEY =
  "porter.samples.prepend-song-shorthand.v1";

export function readPrependSongShorthand() {
  if (typeof localStorage === "undefined") return true;
  try {
    const saved = localStorage.getItem(SONG_SHORTHAND_PREFERENCE_KEY);
    return saved === null ? true : saved === "true";
  } catch (error) {
    console.error("Unable to read song shorthand preference", error);
    return true;
  }
}

export function savePrependSongShorthand(enabled) {
  if (typeof localStorage === "undefined") return;
  try {
    localStorage.setItem(
      SONG_SHORTHAND_PREFERENCE_KEY,
      enabled ? "true" : "false",
    );
  } catch (error) {
    console.error("Unable to save song shorthand preference", error);
  }
}

export function shorthandName(song) {
  return song?.shorthand_name?.trim()
    || song?.short_name?.trim()
    || song?.shorthand?.trim()
    || null;
}

export function displaySampleTitle(sample, prependSongShorthand = true) {
  const title = sample?.title?.trim() || sample?.filename || "";
  if (!prependSongShorthand) return title;
  const shorthand = shorthandName(sample?.song);
  return shorthand ? `${shorthand}: ${title}` : title;
}

export function splitSampleTitle(sample, prependSongShorthand = true) {
  const title = sample?.title?.trim() || sample?.filename || "";
  if (!prependSongShorthand) return { shorthand: null, title };
  const shorthand = shorthandName(sample?.song);
  return {
    shorthand,
    title,
  };
}
