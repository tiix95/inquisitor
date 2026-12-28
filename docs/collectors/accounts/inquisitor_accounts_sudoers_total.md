# inquisitor_accounts_sudoers_total

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `sudo_groups` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de comptes membres d'un groupe administratif. Les groupes retenus sont ceux de `sudo_groups`, lus par `getent group` avec un repli sur `/etc/group`. Deux sources sont fusionnées : le champ des membres du groupe, et les comptes dont c'est le groupe primaire, qui n'y figurent pas. La valeur est l'inventaire des comptes capables de passer root sur cet hôte.

La même option sert au collecteur `process`, qui exempte les répertoires personnels de ces comptes du contrôle du répertoire de travail d'un processus root : voir [`inquisitor_process_root_cwd_allowed`](../process/inquisitor_process_root_cwd_allowed.md). Élargir `sudo_groups` élargit donc aussi cette exemption.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle ; la dérive est portée par [`inquisitor_accounts_sudoers_unexpected`](inquisitor_accounts_sudoers_unexpected.md).

## Trouver la source

```bash
getent group sudo admin
grep inquisitor_accounts_sudoers_total \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande montre les membres déclarés des groupes administratifs par défaut, sans les comptes dont c'est le groupe primaire. La seconde donne la valeur du dernier run.

## Faux positif

Aucun faux positif connu. Un total à zéro sur un hôte qui a bien des administrateurs signale un `sudo_groups` qui ne correspond pas aux groupes réels de cet hôte.
