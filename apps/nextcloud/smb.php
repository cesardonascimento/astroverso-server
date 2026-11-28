<?php
$state = smbclient_state_new();
smbclient_option_set($state, SMBCLIENT_OPT_TIMEOUT, 10000);
smbclient_state_init($state, getenv('ASTROVERSO_DOMAIN') ?: null, getenv('ASTROVERSO_USER'), getenv('ASTROVERSO_SECRET'));
$share = getenv('ASTROVERSO_SHARE') ?: '';
$dir = @smbclient_opendir($state, 'smb://' . getenv('ASTROVERSO_HOST') . '/' . ($share === '' ? '' : rawurlencode($share) . '/'));
if ($dir === false) { echo 'erro ', smbclient_state_errno($state), "\n"; exit(1); }
echo "ok\n";
while ($share === '' && ($entry = smbclient_readdir($state, $dir)) !== false) {
    if ($entry['type'] === 'file share' && substr($entry['name'], -1) !== '$') { echo $entry['name'], "\n"; }
}
smbclient_closedir($state, $dir);
