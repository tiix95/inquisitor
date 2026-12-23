# inquisitor_accounts_sudo_nopasswd_rules

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `sudoers_files` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de lignes sudo accordant une commande sans mot de passe. Sont retenues les lignes non commentées des fichiers de `sudoers_files` qui contiennent `NOPASSWD`, la comparaison étant insensible à la casse. Un hôte normal en compte quelques-unes, livrées par des paquets de sauvegarde ou de supervision. La valeur est donc un inventaire, pas un constat : c'est son changement, suivi par [`inquisitor_accounts_sudo_nopasswd_rules_changed`](inquisitor_accounts_sudo_nopasswd_rules_changed.md), qui porte l'anomalie.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle.

## Trouver la source

```bash
grep -ri NOPASSWD /etc/sudoers /etc/sudoers.d/
grep inquisitor_accounts_sudo_nopasswd_rules \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande reproduit exactement le filtre de l'agent et montre les règles une par une. La seconde donne la valeur du dernier run.

## Faux positif

Aucun faux positif connu. Un zéro surprenant vient souvent d'un fichier illisible, signalé par [`inquisitor_accounts_sudoers_unreadable`](inquisitor_accounts_sudoers_unreadable.md).
