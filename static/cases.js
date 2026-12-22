// Le nom des cases, choisi par le joueur. Les deux côtés se lisent depuis la coupure du milieu :
//   ton côté : la lettre d'abord. a1 = devant à gauche, e4 = au fond à droite.
//   en face  : le chiffre d'abord. 1a = juste devant a1, 4e = au fond à droite.
function nomCase(x, y) {
  const lettre = "abcde"[x];
  return y >= 4 ? lettre + (y - 3) : (4 - y) + lettre;
}
