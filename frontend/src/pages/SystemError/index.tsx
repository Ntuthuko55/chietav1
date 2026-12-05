import { useTranslation } from 'react-i18next';
import { Button } from '../../components/buttons';

export function SystemError() {
  const { t } = useTranslation();
  return (
    <main className="route-message">
      <h1>{t('systemError')}</h1>
      <p>{t('systemErrorSummary')}</p>
      <Button onClick={() => window.location.reload()}>{t('reloadWorkspace')}</Button>
    </main>
  );
}
