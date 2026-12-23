# inquisitor_fail2ban_config_changed

| | |
|---|---|
| Collecteur | [`fail2ban`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | **oui** |
| Alerte | `InquisitorFail2banConfigChanged` (warning) |
| Option | `command_timeout` dans `[fail2ban]` |

## Ce qu'elle mesure

L'agent lance `fail2ban-client -d`, qui rend la configuration que fail2ban a
réellement assemblée, et en garde l'empreinte SHA-256. La série vaut 1 quand
cette empreinte diffère de celle de la baseline. Un changement dans
`jail.local`, dans `jail.d/*`, dans une action ou dans une définition de
filtre est donc attrapé sans que le collecteur connaisse le moindre chemin de
fichier. Le dump contient des secrets, destinataires de mail et lignes de
commande d'action : seule son empreinte est conservée, jamais le dump.

## Alerte associée

`InquisitorFail2banConfigChanged`, sévérité `warning`, sans `for`.

```promql
inquisitor_fail2ban_config_changed > 0
```

La métrique porte aussi le drapeau d'anomalie, donc le filet
`InquisitorAnomalyReported` (info) la voit ; la règle dédiée ne fait
qu'affiner la sévérité.

## Trouver la source

```bash
fail2ban-client -d
python3 -m json.tool /var/lib/inquisitor/baseline/fail2ban.json
journalctl -u inquisitor@slow.service --since -1h | grep fail2ban
```

La première commande montre la configuration effective courante ; le journal
ne contient rien de son contenu, par conception. La baseline ne porte que la
valeur `config_digest`, à comparer, et sa date de modification dit quand elle
a été capturée.

## Faux positif

La série se déclenche à chaque ajout de jail par l'administrateur, qui est
l'opération la plus banale sur cet hôte. Accepter le changement, c'est
recapturer la baseline : `inquisitor baseline --collector fail2ban`.
