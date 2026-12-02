import { request } from "./api";

export const tagsRepository = {
  listActive({ signal } = {}) {
    return request("/api/tag-categories", { signal });
  },

  listAdmin({ signal } = {}) {
    return request("/api/tag-admin/categories", { signal });
  },

  createCategory(values, { signal } = {}) {
    return request("/api/tag-admin/categories", {
      method: "POST",
      body: values,
      signal,
    });
  },

  updateCategory(categoryId, changes, { signal } = {}) {
    return request(`/api/tag-admin/categories/${categoryId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  reorderCategories(orderedIds, { signal } = {}) {
    return request("/api/tag-admin/categories/reorder", {
      method: "POST",
      body: { ordered_ids: orderedIds },
      signal,
    });
  },

  createTag(categoryId, values, { signal } = {}) {
    return request(`/api/tag-admin/categories/${categoryId}/tags`, {
      method: "POST",
      body: values,
      signal,
    });
  },

  updateTag(tagId, changes, { signal } = {}) {
    return request(`/api/tag-admin/tags/${tagId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  reorderTags(categoryId, orderedIds, { signal } = {}) {
    return request(`/api/tag-admin/categories/${categoryId}/tags/reorder`, {
      method: "POST",
      body: { ordered_ids: orderedIds },
      signal,
    });
  },
};
