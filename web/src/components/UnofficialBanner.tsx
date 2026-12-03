export const BANNER_TEXT = "Sitio no oficial. El texto que rige es el publicado por la Gaceta Oficial de Bolivia.";

export function UnofficialBanner() {
  return (
    <div className="banner" role="note">
      {BANNER_TEXT}
    </div>
  );
}
