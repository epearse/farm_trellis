<?php

/**
 * @file
 * Asserts what farm_trellis has left on a site, installed or uninstalled.
 *
 * Run it from the farmOS root with Drush:
 * `drush php:script repos/farm_trellis/tests/live/check_state.php -- installed`
 * (or `-- uninstalled`). It throws if any check fails.
 */

declare(strict_types=1);

$want = $extra[0] ?? 'installed';
$etm = \Drupal::entityTypeManager();
$users = $etm->getStorage('user')->loadByProperties(['name' => 'trellis-integration']);
$user = $users ? reset($users) : NULL;
$consumers = $etm->getStorage('consumer')->loadByProperties(['client_id' => 'trellis']);
$consumer = $consumers ? reset($consumers) : NULL;
$tokens = $user ? $etm->getStorage('oauth2_token')->loadByProperties(['auth_user_id' => $user->id()]) : [];

$state = [
  'farm_activity enabled' => \Drupal::moduleHandler()->moduleExists('farm_activity'),
  'role exists' => (bool) $etm->getStorage('user_role')->load('trellis_integration'),
  'scope exists' => \Drupal::service('plugin.manager.oauth2_scope')->hasDefinition('trellis'),
  'client exists' => (bool) $consumer,
  'client is client_credentials only' => $consumer && array_column($consumer->get('grant_types')->getValue(), 'value') === ['client_credentials'],
  'client acts as trellis-integration' => $consumer && $user && (int) $consumer->get('user_id')->target_id === (int) $user->id(),
  'user active' => $user && $user->isActive(),
  'user roles are only trellis_integration' => $user && $user->getRoles(TRUE) === ['trellis_integration'],
  'tokens for user' => count($tokens),
];
$expect = $want === 'uninstalled'
  ? [
    'farm_activity enabled' => TRUE,
    'role exists' => FALSE,
    'scope exists' => FALSE,
    'client exists' => FALSE,
    'user active' => FALSE,
    'tokens for user' => 0,
  ]
  : [
    'farm_activity enabled' => TRUE,
    'role exists' => TRUE,
    'scope exists' => TRUE,
    'client exists' => TRUE,
    'client is client_credentials only' => TRUE,
    'client acts as trellis-integration' => TRUE,
    'user active' => TRUE,
    'user roles are only trellis_integration' => TRUE,
  ];

$failed = 0;
foreach ($expect as $key => $value) {
  $ok = $state[$key] === $value;
  $failed += $ok ? 0 : 1;
  printf("%s  %s = %s\n", $ok ? 'PASS' : 'FAIL', $key, var_export($state[$key], TRUE));
}
printf("%s: %d/%d\n", $want, count($expect) - $failed, count($expect));
if ($failed) {
  throw new \RuntimeException("farm_trellis state check failed ($want).");
}
