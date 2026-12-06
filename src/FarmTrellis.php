<?php

declare(strict_types=1);

namespace Drupal\farm_trellis;

/**
 * Names the farm_trellis module creates on install.
 */
final class FarmTrellis {

  /**
   * The OAuth2 client id Trellis signs in with.
   */
  const CLIENT_ID = 'trellis';

  /**
   * The service user that holds the trellis_integration role.
   */
  const USERNAME = 'trellis-integration';

  /**
   * The role the trellis scope grants.
   */
  const ROLE = 'trellis_integration';

}
