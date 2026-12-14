<?php
/** drush php:script drush-export.php > before.json (Drupal 7 or 9–11). */
$rows = [];
if (class_exists('Drupal')) {
  $storage = \Drupal::entityTypeManager()->getStorage('node');
  $ids = $storage->getQuery()->accessCheck(TRUE)->condition('status', 1)->execute();
  foreach (array_chunk($ids, 100) as $chunk) {
    foreach ($storage->loadMultiple($chunk) as $node) {
      foreach ($node->getTranslationLanguages() as $langcode => $lang) {
        $n = $node->getTranslation($langcode);
        if (!$n->isPublished()) continue;
        $content = [];
        foreach ($n->getFields() as $field) {
          if (!$field->access('view') || !in_array($field->getFieldDefinition()->getType(), ['text_long', 'text_with_summary', 'text', 'string_long'], TRUE)) continue;
          foreach ($field as $value) {
            $content[] = $value->value;
          }
        }
        $rows[] = ['path' => $n->toUrl()->toString(), 'title' => $n->label(), 'langcode' => $langcode, 'body' => implode("\n", $content)];
      }
    }
    $storage->resetCache($chunk);
  }
}
else {
  $ids = db_query('SELECT nid FROM {node} WHERE status = 1')->fetchCol();
  foreach (array_chunk($ids, 100) as $chunk) {
    foreach (node_load_multiple($chunk) as $n) {
      if (!node_access('view', $n)) continue;
      $fields = field_get_items('node', $n, 'body');
      $rows[] = ['path' => '/' . drupal_get_path_alias('node/' . $n->nid), 'title' => $n->title, 'langcode' => $n->language, 'body' => isset($fields[0]['value']) ? $fields[0]['value'] : ''];
    }
  }
}
echo json_encode($rows, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
