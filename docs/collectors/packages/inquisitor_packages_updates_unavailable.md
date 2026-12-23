# inquisitor_packages_updates_unavailable

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[packages]` |

## Ce qu'elle mesure

L'agent compte les mises à jour en attente avec `apt-get -s -q upgrade`, et bascule sur `apt list --upgradable` si cette commande échoue. La métrique vaut 1 quand aucun des deux frontaux apt n'a pu répondre, 0 sinon. À 1, `inquisitor_packages_updates_pending` et `inquisitor_packages_security_updates_pending` ne sont pas émises : l'absence de mises à jour en attente n'est alors pas une bonne nouvelle, c'est une absence de mesure.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie, donc pas de couverture par `InquisitorAnomalyReported`. À surveiller directement si vous alertez sur le retard de mises à jour, sans quoi la série déclenchante disparaît silencieusement.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
apt-get -s -q upgrade
```

Le journal porte la ligne `packages: no apt front-end available for pending updates`. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours. La simulation refaite à la main montre l'erreur réelle : verrou tenu par un autre processus, index absents, ou dépassement de `command_timeout`.

## Faux positif

Aucun faux positif connu. Un dépassement de délai répété se règle en montant `command_timeout` dans `[packages]`.
