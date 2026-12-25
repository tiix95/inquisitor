# inquisitor_fail2ban_server_running

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `pid_path` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lit le premier mot de `pid_path`, le prend pour un pid, puis compare
`/proc/<pid>/comm` à `fail2ban-server`. La série vaut 1 quand ce processus est
vivant, 0 sinon. La vérification du nom n'est pas décorative : un fichier pid
survit au processus qu'un `kill -9` a emporté, et le noyau recycle les pid,
donc la seule présence de `/proc/<pid>` ne prouve rien.

Ce contrôle vient en plus de l'état de l'unité. Celle-ci peut se lire
`active` alors que le serveur derrière elle a disparu, et un contrôle qui
n'interrogerait que systemd déclarerait cet hôte protégé.

**Ce que cette série ne voit pas** : un serveur vivant mais qui ne répond
plus. Le processus existe, son nom est le bon, la série vaut 1, et plus aucun
bannissement ne part. Savoir si le serveur répond demanderait de se connecter
à sa socket de contrôle, donc d'accorder `CAP_DAC_OVERRIDE` à l'agent ; la
raison de ce refus est dans le [README du collecteur](README.md). Lisez cette
série à côté de `inquisitor_fail2ban_database_age_seconds` et de
`inquisitor_fail2ban_jail_bans_recent`, qui montrent, eux, si quelque chose
est encore écrit.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la série est purement
contextuelle, la plupart des hôtes ne faisant pas tourner fail2ban. C'est sa
jumelle inverse `inquisitor_fail2ban_server_dead`, émise seulement quand
`fail2ban_expected` est vrai, qui déclenche `InquisitorFail2banDown`.

## Trouver la source

```bash
cat /run/fail2ban/fail2ban.pid
cat /proc/$(cat /run/fail2ban/fail2ban.pid)/comm
systemctl status fail2ban
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

Les deux premières commandes refont exactement la lecture de l'agent ;
adaptez le chemin si `pid_path` a été redéfini. La troisième distingue un
serveur jamais démarré d'un serveur mort en route. Le journal de l'agent
porte le chemin testé et le pid trouvé, ou `nothing` quand le fichier ne dit
rien d'exploitable.

## Faux positif

Un serveur dont le pid est écrit ailleurs que dans `/run/fail2ban` remonte un
0 permanent. Pointez `pid_path` vers le chemin réellement utilisé, dans
`[fail2ban]` ; `systemctl show fail2ban -p PIDFile` le donne.
