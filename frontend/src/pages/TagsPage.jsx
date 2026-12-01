import {
  ActionIcon,
  Alert,
  Badge,
  Button,
  Center,
  Checkbox,
  Container,
  Group,
  Loader,
  Paper,
  SegmentedControl,
  Stack,
  Switch,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import {
  IconArrowDown,
  IconArrowLeft,
  IconArrowUp,
  IconPlus,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: options.body
      ? { "Content-Type": "application/json", ...options.headers }
      : options.headers,
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // Keep the HTTP status message.
    }
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function move(items, index, direction) {
  const target = index + direction;
  if (target < 0 || target >= items.length) return items;
  const result = [...items];
  [result[index], result[target]] = [result[target], result[index]];
  return result;
}

export default function TagsPage() {
  const navigate = useNavigate();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [showRetired, setShowRetired] = useState(false);

  async function load() {
    const data = await api("/tag-admin/categories");
    setCategories(data);
  }

  useEffect(() => {
    load()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  async function run(action) {
    setSaving(true);
    setError(null);
    try {
      await action();
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function addCategory(event) {
    event.preventDefault();
    const name = newCategoryName.trim();
    if (!name) return;
    await run(() => api("/tag-admin/categories", {
      method: "POST",
      body: JSON.stringify({ name }),
    }));
    setNewCategoryName("");
  }

  async function reorderCategory(index, direction) {
    const ordered = move(categories, index, direction);
    if (ordered === categories) return;
    await run(() => api("/tag-admin/categories/reorder", {
      method: "POST",
      body: JSON.stringify({ ordered_ids: ordered.map((item) => item.id) }),
    }));
  }

  if (loading) {
    return <Center py="xl"><Stack align="center"><Loader /><Text c="dimmed">Loading tags...</Text></Stack></Center>;
  }

  const visibleCategories = showRetired
    ? categories
    : categories.filter((category) => category.active);

  return (
    <Container component="main" size="md" py={{ base: "md", sm: "xl" }}>
      <Stack gap="lg">
        <Group justify="space-between" align="center">
          <Group gap="sm">
            <ActionIcon variant="subtle" size="lg" aria-label="Back to samples" onClick={() => navigate("/")}>
              <IconArrowLeft size={20} aria-hidden="true" />
            </ActionIcon>
            <div>
              <Title order={1} size="h2">Tag administration</Title>
              <Text c="dimmed" size="sm">Manage the tags available for songs and samples.</Text>
            </div>
          </Group>
          <Switch label="Show retired" checked={showRetired} onChange={(event) => setShowRetired(event.currentTarget.checked)} />
        </Group>

        {error && <Alert color="red" title="Something went wrong" withCloseButton onClose={() => setError(null)}>{error}</Alert>}

        <Paper component="form" withBorder p="md" onSubmit={addCategory}>
          <Group align="end">
            <TextInput label="New category" placeholder="e.g. Instrument" value={newCategoryName} onChange={(event) => setNewCategoryName(event.currentTarget.value)} style={{ flex: 1 }} />
            <Button type="submit" leftSection={<IconPlus size={16} />} disabled={saving || !newCategoryName.trim()}>Add category</Button>
          </Group>
        </Paper>

        <Stack gap="md">
          {visibleCategories.map((category) => {
            const fullIndex = categories.findIndex((item) => item.id === category.id);
            return (
              <CategoryCard
                key={category.id}
                category={category}
                saving={saving}
                canMoveUp={fullIndex > 0}
                canMoveDown={fullIndex < categories.length - 1}
                onMoveUp={() => reorderCategory(fullIndex, -1)}
                onMoveDown={() => reorderCategory(fullIndex, 1)}
                run={run}
              />
            );
          })}
        </Stack>
      </Stack>
    </Container>
  );
}

function CategoryCard({ category, saving, canMoveUp, canMoveDown, onMoveUp, onMoveDown, run }) {
  const [name, setName] = useState(category.name);
  const [newTagName, setNewTagName] = useState("");

  useEffect(() => setName(category.name), [category.name]);

  function update(changes) {
    return run(() => api(`/tag-admin/categories/${category.id}`, {
      method: "PATCH",
      body: JSON.stringify(changes),
    }));
  }

  async function addTag(event) {
    event.preventDefault();
    const tagName = newTagName.trim();
    if (!tagName) return;
    await run(() => api(`/tag-admin/categories/${category.id}/tags`, {
      method: "POST",
      body: JSON.stringify({ name: tagName }),
    }));
    setNewTagName("");
  }

  async function reorderTag(index, direction) {
    const ordered = move(category.tags, index, direction);
    if (ordered === category.tags) return;
    await run(() => api(`/tag-admin/categories/${category.id}/tags/reorder`, {
      method: "POST",
      body: JSON.stringify({ ordered_ids: ordered.map((item) => item.id) }),
    }));
  }

  return (
    <Paper withBorder p="md" opacity={category.active ? 1 : 0.65}>
      <Stack gap="md">
        <Group justify="space-between" align="end" wrap="wrap">
          <TextInput
            label="Category name"
            value={name}
            onChange={(event) => setName(event.currentTarget.value)}
            onBlur={() => name.trim() && name.trim() !== category.name && update({ name: name.trim() })}
            disabled={saving}
            style={{ flex: 1, minWidth: 220 }}
          />
          <Group gap="xs">
            <ActionIcon variant="subtle" aria-label={`Move ${category.name} up`} disabled={saving || !canMoveUp} onClick={onMoveUp}><IconArrowUp size={18} /></ActionIcon>
            <ActionIcon variant="subtle" aria-label={`Move ${category.name} down`} disabled={saving || !canMoveDown} onClick={onMoveDown}><IconArrowDown size={18} /></ActionIcon>
            <Button variant={category.active ? "light" : "filled"} color={category.active ? "red" : "blue"} disabled={saving} onClick={() => update({ active: !category.active })}>
              {category.active ? "Retire category" : "Reactivate category"}
            </Button>
          </Group>
        </Group>

        <Group align="end" wrap="wrap">
          <Stack gap={4}>
            <Text size="sm" fw={500}>Selection</Text>
            <SegmentedControl
              value={category.selection_mode}
              data={[{ label: "Single", value: "single" }, { label: "Multiple", value: "multiple" }]}
              onChange={(value) => update({ selection_mode: value })}
              disabled={saving}
            />
          </Stack>
          <Checkbox label="Available for songs" checked={category.applies_to_songs} onChange={(event) => update({ applies_to_songs: event.currentTarget.checked })} disabled={saving} />
          <Checkbox label="Available for samples" checked={category.applies_to_samples} onChange={(event) => update({ applies_to_samples: event.currentTarget.checked })} disabled={saving} />
        </Group>

        <Stack gap="xs">
          <Text fw={600}>Tags</Text>
          {category.tags.length === 0 && <Text c="dimmed" size="sm">No tags in this category.</Text>}
          {category.tags.map((tag, index) => (
            <TagRow
              key={tag.id}
              tag={tag}
              saving={saving}
              canMoveUp={index > 0}
              canMoveDown={index < category.tags.length - 1}
              onMoveUp={() => reorderTag(index, -1)}
              onMoveDown={() => reorderTag(index, 1)}
              run={run}
            />
          ))}
        </Stack>

        <Group component="form" align="end" onSubmit={addTag}>
          <TextInput label="New tag" placeholder="Tag name" value={newTagName} onChange={(event) => setNewTagName(event.currentTarget.value)} style={{ flex: 1 }} />
          <Button type="submit" variant="light" leftSection={<IconPlus size={16} />} disabled={saving || !newTagName.trim()}>Add tag</Button>
        </Group>
      </Stack>
    </Paper>
  );
}

function TagRow({ tag, saving, canMoveUp, canMoveDown, onMoveUp, onMoveDown, run }) {
  const [name, setName] = useState(tag.name);
  useEffect(() => setName(tag.name), [tag.name]);

  function update(changes) {
    return run(() => api(`/tag-admin/tags/${tag.id}`, {
      method: "PATCH",
      body: JSON.stringify(changes),
    }));
  }

  return (
    <Paper withBorder p="xs" opacity={tag.active ? 1 : 0.6}>
      <Group wrap="wrap" align="center">
        <TextInput
          aria-label={`Tag name for ${tag.name}`}
          value={name}
          onChange={(event) => setName(event.currentTarget.value)}
          onBlur={() => name.trim() && name.trim() !== tag.name && update({ name: name.trim() })}
          disabled={saving}
          style={{ flex: "1 1 220px" }}
        />
        <Badge variant="light" color="blue">{tag.song_usage_count} songs</Badge>
        <Badge variant="light" color="gray">{tag.sample_usage_count} samples</Badge>
        <ActionIcon variant="subtle" aria-label={`Move ${tag.name} up`} disabled={saving || !canMoveUp} onClick={onMoveUp}><IconArrowUp size={17} /></ActionIcon>
        <ActionIcon variant="subtle" aria-label={`Move ${tag.name} down`} disabled={saving || !canMoveDown} onClick={onMoveDown}><IconArrowDown size={17} /></ActionIcon>
        <Button size="compact-sm" variant="subtle" color={tag.active ? "red" : "blue"} disabled={saving} onClick={() => update({ active: !tag.active })}>
          {tag.active ? "Retire" : "Reactivate"}
        </Button>
      </Group>
    </Paper>
  );
}
