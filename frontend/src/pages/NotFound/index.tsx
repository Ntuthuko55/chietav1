import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { Button } from '../../components/buttons';

export function NotFound() {
  const { t } = useTranslation();
  return (
    <div className="route-message">
      <h1>{t('notFound')}</h1>
      <p>{t('notFoundSummary')}</p>
      <Button asChild>
        <Link to="/">{t('returnHome')}</Link>
      </Button>
    </div>
  );
}
