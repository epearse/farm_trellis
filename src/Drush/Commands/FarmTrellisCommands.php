<?php

declare(strict_types=1);

namespace Drupal\farm_trellis\Drush\Commands;

use Drupal\Core\Entity\EntityTypeManagerInterface;
use Drupal\farm_trellis\FarmTrellis;
use Drush\Attributes as CLI;
use Drush\Commands\AutowireTrait;
use Drush\Commands\DrushCommands;

/**
 * Drush commands for the Trellis OAuth2 client.
 */
final class FarmTrellisCommands extends DrushCommands {

  use AutowireTrait;

  /**
   * The shortest secret the command accepts.
   */
  const MIN_SECRET_LENGTH = 32;

  public function __construct(
    private readonly EntityTypeManagerInterface $entityTypeManager,
  ) {
    parent::__construct();
  }

  /**
   * Set the Trellis client secret, read from stdin.
   *
   * Generate the secret in Trellis's secret store first, then pipe it in. The
   * secret is never accepted as an argument, because process lists and shell
   * history can show arguments. Drupal stores only its hash.
   */
  #[CLI\Command(name: 'farm_trellis:set-secret')]
  #[CLI\Usage(name: 'printf %s "$SECRET" | drush farm_trellis:set-secret', description: 'Set the secret of the trellis client.')]
  public function setSecret(): int {
    $secret = trim((string) stream_get_contents(STDIN));
    if (strlen($secret) < self::MIN_SECRET_LENGTH) {
      $this->logger()->error(dt('Pipe a secret of at least @n characters into stdin.', ['@n' => self::MIN_SECRET_LENGTH]));
      return self::EXIT_FAILURE;
    }
    $consumers = $this->entityTypeManager->getStorage('consumer')
      ->loadByProperties(['client_id' => FarmTrellis::CLIENT_ID]);
    if (empty($consumers)) {
      $this->logger()->error(dt('The trellis client does not exist. Is farm_trellis enabled?'));
      return self::EXIT_FAILURE;
    }
    $consumer = reset($consumers);
    $consumer->set('secret', $secret);
    $consumer->save();
    $this->logger()->success(dt('Secret set on the trellis client.'));
    return self::EXIT_SUCCESS;
  }

}
