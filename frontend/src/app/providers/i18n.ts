import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import common from '../../locales/en-ZA/common.json';

void i18n.use(initReactI18next).init({
  lng: 'en-ZA',
  fallbackLng: 'en-ZA',
  resources: { 'en-ZA': { translation: common } },
  interpolation: { escapeValue: false },
});
