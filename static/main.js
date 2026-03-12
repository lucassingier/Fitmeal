const PRODUCTS = {
    feculent: [
      'Riz basmati', 'Riz complet', 'Pâtes complètes', 'Quinoa',
      'Boulgour', 'Couscous complet', 'Patate douce', 'Flocons d’avoine'
    ],
    proteine: [
      'Blanc de poulet', 'Filet de dinde', 'Saumon', 'Thon au naturel',
      'Œufs', 'Tofu ferme', 'Tempeh', 'Seitan', 'Pois chiches cuits', 'Lentilles corail'
    ],
    lipide: [
      'Huile d’olive', 'Avocat', 'Amandes', 'Noix de cajou', 'Graines de chia', 'Beurre de cacahuète'
    ],
    legume: [
      'Brocoli', 'tomates', 'Courgette', 'Carottes', 'Épinards', 'Poivron rouge', 'Haricots verts'
    ],
    fruit: [
      'Banane', 'Pomme', 'Fraises', 'Myrtilles', 'Orange', 'Kiwi'
    ]
  };
  
  function optionElements(list) {
    const opts = list.map(v => `<option value="${v}">${v}</option>`).join('');
    return `<option value="" disabled selected>— Sélectionner —</option>` + opts;
  }
  
  function updateProductSelect(catSelect) {
    const row = catSelect.closest('.ing-row');
    const nameSelect = row.querySelector('select[name="ing_name[]"]');
    const cat = catSelect.value;
    const items = PRODUCTS[cat] || [];
    nameSelect.innerHTML = optionElements(items);
  }
  
  function ingredientRowTemplate() {
    const categories = ['feculent','proteine','lipide','legume','fruit'];
    const catLabels = {
      feculent:'Féculent', proteine:'Protéine', lipide:'Lipide', legume:'Légume', fruit:'Fruit'
    };
    const defaultCat = 'feculent';
    const catOpts = categories.map(c => `<option value="${c}" ${c===defaultCat?'selected':''}>${catLabels[c]}</option>`).join('');
    const productOpts = optionElements(PRODUCTS[defaultCat]);
  
    return `
    <div class="ing-row">
      <div>
        <label>Ingrédient</label>
        <select name="ing_name[]">${productOpts}</select>
      </div>
      <div>
        <label>Catégorie</label>
        <select name="ing_category[]" class="ing-category" onchange="updateProductSelect(this)">${catOpts}</select>
      </div>
      <div>
        <label>DLUO</label>
        <input type="date" name="ing_expires[]">
      </div>
      <div>
        <label>Qté</label>
        <input type="text" name="ing_qty[]" placeholder="ex: 120">
      </div>
      <div>
        <label>Unité</label>
        <input type="text" name="ing_unit[]" placeholder="g, ml, ...">
      </div>
      <div>
        <button class="remove" type="button" onclick="removeRow(this)">Retirer</button>
      </div>
    </div>`;
  }
  
  function addIngredientRow(){
    const container = document.getElementById('ingredients');
    const temp = document.createElement('div');
    temp.innerHTML = ingredientRowTemplate();
    container.appendChild(temp.firstElementChild);
  }
  
  function removeRow(btn){
    const row = btn.closest('.ing-row');
    if(row && row.parentElement){
      row.parentElement.removeChild(row);
    }
  }
  
  // Pré-remplir une 1ère ligne au chargement
  document.addEventListener('DOMContentLoaded', () => { addIngredientRow(); });