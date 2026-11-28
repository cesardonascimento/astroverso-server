<?php
$state = smbclient_state_new();
smbclient_option_set($state, SMBCLIENT_OPT_TIMEOUT, 10000);
smbclient_state_init($state, getenv('ASTROVERSO_DOMAIN') ?: null, getenv('ASTROVERSO_USER'), getenv('ASTROVERSO_SECRET'));
$dir = @smbclient_opendir($state, 'smb://' . getenv('ASTROVERSO_HOST') . '/' . rawurlencode(getenv('ASTROVERSO_SHARE')) . '/');
if ($dir === false) { echo 'erro ', smbclient_state_errno($state), "\n"; exit(1); }
smbclient_closedir($state, $dir);
echo "ok\n";
