import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";

const NO_TAG = "__NO_TAG__";

const SampleFilterContext = createContext(null);

export { NO_TAG };

export function SampleFilterProvider({ children }) {
  const [filters, setFilters] = useState({});
  const [filterSongSamples, setFilterSongSamples] = useState(false);

  const setCategoryFilter = useCallback((categoryId, values) => {
    const normalisedValues = Array.from(new Set(values.map(String)));

    setFilters((current) => {
      const next = { ...current };

      if (normalisedValues.length === 0) {
        delete next[String(categoryId)];
      } else {
        next[String(categoryId)] = normalisedValues;
      }

      return next;
    });
  }, []);

  const clearFilters = useCallback(() => {
    setFilters({});
    setFilterSongSamples(false);
  }, []);

  const activeFilterCount = useMemo(
    () => Object.values(filters).reduce(
      (total, values) => total + values.length,
      0
    ),
    [filters]
  );

  const sampleMatchesFilters = useCallback(
    (sample) => {
      const entries = Object.entries(filters);

      if (entries.length === 0) {
        return true;
      }

      return entries.every(([categoryId, selectedValues]) => {
        const numericCategoryId = Number(categoryId);
        const sampleTagIds = (sample.tags ?? [])
          .filter((tag) => tag.category_id === numericCategoryId)
          .map((tag) => String(tag.id));

        const includesNoTag = selectedValues.includes(NO_TAG);
        const selectedTagIds = selectedValues.filter(
          (value) => value !== NO_TAG
        );

        const matchesSelectedTag = selectedTagIds.some(
          (tagId) => sampleTagIds.includes(tagId)
        );

        const matchesNoTag = includesNoTag && sampleTagIds.length === 0;

        return matchesSelectedTag || matchesNoTag;
      });
    },
    [filters]
  );

  const filterSamples = useCallback(
    (samples) => samples.filter(sampleMatchesFilters),
    [sampleMatchesFilters]
  );

  const value = useMemo(
    () => ({
      filters,
      setCategoryFilter,
      clearFilters,
      activeFilterCount,
      sampleMatchesFilters,
      filterSamples,
      filterSongSamples,
      setFilterSongSamples,
    }),
    [
      filters,
      setCategoryFilter,
      clearFilters,
      activeFilterCount,
      sampleMatchesFilters,
      filterSamples,
      filterSongSamples,
    ]
  );

  return (
    <SampleFilterContext.Provider value={value}>
      {children}
    </SampleFilterContext.Provider>
  );
}

export function useSampleFilters() {
  const context = useContext(SampleFilterContext);

  if (!context) {
    throw new Error(
      "useSampleFilters must be used inside SampleFilterProvider"
    );
  }

  return context;
}
