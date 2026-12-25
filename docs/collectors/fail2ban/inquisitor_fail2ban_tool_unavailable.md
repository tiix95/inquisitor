# inquisitor_fail2ban_tool_unavailable

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | `tool` (`fail2ban`, `systemctl`) |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `config_dir` dans `[fail2ban]` |

## Ce qu'elle mesure

Deux séries, deux tests différents.

`tool="fail2ban"` est le test de présence de l'installation elle-même :
l'agent regarde si le répertoire `config_dir`, `/etc/fail2ban` par défaut,
existe. Il n'y a pas de binaire à chercher, le collecteur ne lance plus aucune
commande fail2ban.

`tool="systemctl"` vaut 1 quand `systemctl` n'est pas installé. Seules
`service_active` et `service_inactive` sont alors sautées ; le processus
serveur et la base de bannissements restent lus.

Tant que fail2ban n'est pas installé, **le collecteur n'émet rien d'autre que
`tool_unavailable{tool="fail2ban"}` à 1**, pas même le contrôle de service, et
`server_dead` à 1 si `fail2ban_expected` est vrai. Un hôte sans fail2ban reste
donc silencieux : ni série de jail, ni série de base, ni ligne de journal
répétée toutes les cinq minutes.

## Alerte associée

Aucune règle dédiée, et la métrique ne porte pas le drapeau d'anomalie :
elle est purement contextuelle, et sert à l'inventaire des dégradations de
visibilité de l'agent. Quand `fail2ban_expected` est à `true`, c'est
`inquisitor_fail2ban_server_dead` qui porte le constat, et donc
`InquisitorFail2banDown` qui alerte.

## Trouver la source

```bash
grep inquisitor_fail2ban_tool_unavailable \
    /var/lib/prometheus/node-exporter/inquisitor_fail2ban.prom
ls -d /etc/fail2ban
command -v systemctl
```

La première ligne dit quel outil manque, label par label. Les deux suivantes
refont la lecture de l'agent : un répertoire absent ou une commande
introuvable confirment le constat.

## Faux positif

Aucun faux positif connu. Sur un hôte sans fail2ban, la série à 1 est le
comportement voulu. Un hôte dont la configuration fail2ban vit ailleurs que
dans `/etc/fail2ban` remonte un 1 permanent et se tait sur tout le reste :
pointez `config_dir` vers le répertoire réellement utilisé.
