import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Projects } from './Projects';
import { Project } from './Project';
import { VoicePage } from './Voice';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Projects />} />
        <Route path="/voice" element={<VoicePage />} />
        <Route path="/p/:name" element={<Project />} />
        <Route path="/p/:name/:tab" element={<Project />} />
        <Route path="*" element={<Projects />} />
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
);
