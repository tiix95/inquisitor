# inquisitor_accounts_sudo_nopasswd_rules_changed

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorSudoRulesChanged` (warning) |
| Option | `sudoers_files` dans `[accounts]` |

## Ce qu'elle mesure

Vaut 1 quand l'empreinte de l'ensemble trié des règles `NOPASSWD` diffère de celle de la baseline, 0 sinon. Une seule empreinte couvre toutes les règles : ajout, suppression et modification donnent le même 1. Une ligne `NOPASSWD: ALL` déposée dans `/etc/sudoers.d` donne un root sans secret, et ce répertoire est rarement relu. La série n'est pas émise tant qu'aucun fichier sudoers n'est lisible, ni avant la première capture de baseline.

## Alerte associée

`InquisitorSudoRulesChanged`, sévérité `warning`. La règle couvre aussi [`inquisitor_accounts_sudoers_unexpected`](inquisitor_accounts_sudoers_unexpected.md) :

```promql
inquisitor_accounts_sudo_nopasswd_rules_changed > 0
  or inquisitor_accounts_sudoers_unexpected > 0
```

Aucun `for` : l'empreinte est stable d'un run à l'autre, elle ne revient jamais d'elle-même à sa valeur de référence.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h \
    | grep 'sudo NOPASSWD rules changed'
grep -ri NOPASSWD /etc/sudoers /etc/sudoers.d/
```

La première commande date le constat. La seconde liste les règles actuelles ; la baseline ne stocke qu'une empreinte, donc la comparaison ligne à ligne se fait avec votre gestion de configuration.

## Faux positif

Toute modification légitime des règles `NOPASSWD`, livraison de paquet comprise, laisse la valeur à 1 jusqu'à la recapture de la baseline :

```bash
inquisitor baseline --collector accounts
```
