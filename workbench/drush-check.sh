#!/bin/sh
set -eu
# Run from the root of a trusted Drupal site. Supply the absolute path of drush-export.php.
case "$1" in /*) ;; *) echo "Expected absolute script path" >&2;exit 1;; esac
vendor/bin/drush php:script "$1"
