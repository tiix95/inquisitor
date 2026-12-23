# inquisitor_accounts_uid0

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre total de comptes dont l'UID vaut 0 dans la base des comptes. Sur un hôte sain, la valeur est de 1 : root. Elle est le total brut, sans jugement ; c'est [`inquisitor_accounts_uid0_extra`](inquisitor_accounts_uid0_extra.md) qui porte le constat et l'alerte. Garder les deux séries permet de distinguer « un compte d'UID 0 en trop » de « root a disparu de la base », ce second cas donnant 0 ici.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. La série est contextuelle, elle accompagne `InquisitorRootAccountAdded`.

## Trouver la source

```bash
getent passwd | awk -F: '$3 == 0'
journalctl -u inquisitor@slow.service --since -1h | grep 'UID 0'
```

La première commande liste les comptes d'UID 0 vus par l'agent. La seconde montre le constat journalisé quand plusieurs comptes partagent cet UID.

## Faux positif

Aucun faux positif connu.
