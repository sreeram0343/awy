"use client";

import React, { useState, useEffect } from "react";
import { Sidebar, NavTab } from "../components/Sidebar";
import { TopHeader } from "../components/TopHeader";
import { HomeDashboard } from "../components/HomeDashboard";
import { VehicleCatalogView } from "../components/VehicleCatalogView";
import { VehicleComparisonView } from "../components/VehicleComparisonView";
import { VehicleDetailsModal } from "../components/VehicleDetailsModal";
import { VehicleAdminModal } from "../components/VehicleAdminModal";
import { TestDriveModal } from "../components/TestDriveModal";
import { DealershipCRM } from "../components/DealershipCRM";
import { FinanceCalculator } from "../components/FinanceCalculator";
import { VoiceAssistant } from "../components/VoiceAssistant";
import { ChatView } from "../components/ChatView";
import { AgentsPanel } from "../components/AgentsPanel";
import { MemoryPanel } from "../components/MemoryPanel";
import { TasksView } from "../components/TasksView";
import { IntegrationsPanel } from "../components/IntegrationsPanel";
import { AnalyticsView } from "../components/AnalyticsView";
import { CommandPalette } from "../components/CommandPalette";
import { VoiceSettingsModal } from "../components/VoiceSettingsModal";
import { HelpModal } from "../components/HelpModal";
import { Vehicle } from "../components/VehicleCard";
import { API_V1_BASE } from "../lib/api";

export default function Home() {
  const [activeTab, setActiveTab] = useState<NavTab>("home");
  const [language, setLanguage] = useState<"en" | "ml">("en");
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [isCommandPaletteOpen, setIsCommandPaletteOpen] = useState(false);
  const [isVoiceSettingsOpen, setIsVoiceSettingsOpen] = useState(false);
  const [isHelpOpen, setIsHelpOpen] = useState(false);
  const [externalPrompt, setExternalPrompt] = useState<string | null>(null);

  // Vehicle Management State
  const [allCatalogVehicles, setAllCatalogVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicleForDetails, setSelectedVehicleForDetails] = useState<Vehicle | null>(null);
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [selectedVehicleForTestDrive, setSelectedVehicleForTestDrive] = useState<Vehicle | null>(null);
  const [isTestDriveModalOpen, setIsTestDriveModalOpen] = useState(false);
  const [comparingVehicles, setComparingVehicles] = useState<Vehicle[]>([]);
  const [favourites, setFavourites] = useState<string[]>(["11111111-1111-1111-1111-111111111111", "33333333-3333-3333-3333-333333333333"]);
  const [vehicleToEdit, setVehicleToEdit] = useState<Vehicle | null>(null);
  const [isAdminModalOpen, setIsAdminModalOpen] = useState(false);

  // Fetch initial catalog vehicles
  useEffect(() => {
    const loadVehicles = async () => {
      try {
        const res = await fetch(`${API_V1_BASE}/vehicles`);
        if (res.ok) {
          const json = await res.json();
          if (json.data && Array.isArray(json.data)) {
            setAllCatalogVehicles(json.data);
            return;
          }
        }
      } catch {
        // Fallback handled gracefully
      }
    };
    loadVehicles();
  }, []);

  const handleSelectTab = (tab: NavTab) => {
    if (tab === "settings") {
      setIsVoiceSettingsOpen(true);
      return;
    }
    if (tab === "help") {
      setIsHelpOpen(true);
      return;
    }
    setActiveTab(tab);
  };

  const handlePromptSelect = (prompt: string) => {
    setExternalPrompt(prompt);
    setActiveTab("home");
  };

  const handleSelectVehicleForDetails = (vehicle: Vehicle) => {
    setSelectedVehicleForDetails(vehicle);
    setIsDetailsModalOpen(true);
  };

  const handleSelectVehicleForTestDrive = (vehicle: Vehicle) => {
    setSelectedVehicleForTestDrive(vehicle);
    setIsTestDriveModalOpen(true);
  };

  const handleSelectVehicleForEMI = (vehicle: Vehicle) => {
    setSelectedVehicleForDetails(vehicle);
    setActiveTab("finance");
  };

  const handleToggleCompare = (vehicle: Vehicle) => {
    if (comparingVehicles.some((v) => v.id === vehicle.id)) {
      setComparingVehicles(comparingVehicles.filter((v) => v.id !== vehicle.id));
    } else {
      if (comparingVehicles.length >= 3) {
        alert("Maximum 3 vehicles can be compared side-by-side.");
        return;
      }
      setComparingVehicles([...comparingVehicles, vehicle]);
    }
  };

  const handleToggleFavourite = (vehicle: Vehicle) => {
    if (favourites.includes(vehicle.id)) {
      setFavourites(favourites.filter((id) => id !== vehicle.id));
    } else {
      setFavourites([...favourites, vehicle.id]);
    }
  };

  const handleOpenAddVehicle = () => {
    setVehicleToEdit(null);
    setIsAdminModalOpen(true);
  };

  const handleOpenEditVehicle = (vehicle: Vehicle) => {
    setVehicleToEdit(vehicle);
    setIsAdminModalOpen(true);
  };

  const handleSaveVehicleSuccess = (saved: Vehicle) => {
    setAllCatalogVehicles((prev) => {
      const idx = prev.findIndex((v) => v.id === saved.id);
      if (idx >= 0) {
        const updated = [...prev];
        updated[idx] = saved;
        return updated;
      }
      return [saved, ...prev];
    });
    if (selectedVehicleForDetails?.id === saved.id) {
      setSelectedVehicleForDetails(saved);
    }
  };

  const handleDeleteVehicleSuccess = (id: string) => {
    setAllCatalogVehicles((prev) => prev.filter((v) => v.id !== id));
    setComparingVehicles((prev) => prev.filter((v) => v.id !== id));
    if (selectedVehicleForDetails?.id === id) {
      setIsDetailsModalOpen(false);
      setSelectedVehicleForDetails(null);
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-white text-slate-900 selection:bg-blue-600 selection:text-white font-sans antialiased">
      {/* 1. Slim Left Sidebar matching reference screenshot */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={handleSelectTab}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
      />

      {/* 2. Main Application Container */}
      <div className="flex flex-1 flex-col overflow-hidden bg-slate-50/40">
        {/* Top Header Bar */}
        <TopHeader
          onOpenMobileMenu={() => setMobileSidebarOpen(true)}
          onOpenCommandPalette={() => setIsCommandPaletteOpen(true)}
          language={language}
          setLanguage={setLanguage}
          onSelectPrompt={handlePromptSelect}
        />

        {/* Dynamic Views Area */}
        <main className="flex-1 overflow-y-auto">
          {activeTab === "home" && (
            <HomeDashboard
              language={language}
              setActiveTab={handleSelectTab}
              onOpenVoiceSettings={() => setIsVoiceSettingsOpen(true)}
              externalPrompt={externalPrompt}
              onClearExternalPrompt={() => setExternalPrompt(null)}
              onSelectVehicleForDetails={handleSelectVehicleForDetails}
              onOpenTestDrive={handleSelectVehicleForTestDrive}
              onOpenEMI={handleSelectVehicleForEMI}
            />
          )}

          {activeTab === "vehicles" && (
            <VehicleCatalogView
              language={language}
              onSelectVehicleForDetails={handleSelectVehicleForDetails}
              onSelectVehicleForEMI={handleSelectVehicleForEMI}
              onSelectVehicleForTestDrive={handleSelectVehicleForTestDrive}
              onOpenCompareView={() => setActiveTab("compare")}
              comparingVehicles={comparingVehicles}
              onToggleCompare={handleToggleCompare}
              onOpenAddVehicleModal={handleOpenAddVehicle}
              favourites={favourites}
              onToggleFavourite={handleToggleFavourite}
            />
          )}

          {activeTab === "compare" && (
            <VehicleComparisonView
              vehicles={comparingVehicles}
              allVehicles={allCatalogVehicles}
              onRemoveVehicle={(id) => setComparingVehicles(comparingVehicles.filter((v) => v.id !== id))}
              onAddVehicle={(v) => handleToggleCompare(v)}
              language={language}
              onOpenTestDrive={handleSelectVehicleForTestDrive}
              onOpenEMI={handleSelectVehicleForEMI}
              onAskAI={handlePromptSelect}
              onOpenDetails={handleSelectVehicleForDetails}
            />
          )}

          {activeTab === "crm" && (
            <DealershipCRM
              language={language}
              prefilledVehicle={selectedVehicleForDetails}
            />
          )}

          {activeTab === "finance" && (
            <FinanceCalculator
              language={language}
              selectedVehicle={selectedVehicleForDetails}
            />
          )}

          {activeTab === "voice" && (
            <div className="py-6">
              <VoiceAssistant
                language={language}
                setLanguage={setLanguage}
                setGlobalConnectionState={() => {}}
                onOpenAgentsTab={() => setActiveTab("agents")}
                onOpenMemoryTab={() => setActiveTab("memory")}
              />
            </div>
          )}

          {activeTab === "chat" && (
            <ChatView language={language} />
          )}

          {activeTab === "agents" && (
            <AgentsPanel
              language={language}
              onSelectAgentPrompt={handlePromptSelect}
            />
          )}

          {activeTab === "memory" && (
            <MemoryPanel language={language} />
          )}

          {activeTab === "tasks" && (
            <TasksView
              language={language}
              onTriggerVoiceQuery={handlePromptSelect}
            />
          )}

          {activeTab === "integrations" && (
            <IntegrationsPanel language={language} />
          )}

          {activeTab === "analytics" && (
            <AnalyticsView language={language} />
          )}
        </main>
      </div>

      {/* 3. Global Interactive Modals */}
      <VehicleDetailsModal
        vehicle={selectedVehicleForDetails}
        isOpen={isDetailsModalOpen}
        onClose={() => setIsDetailsModalOpen(false)}
        language={language}
        isFavourite={selectedVehicleForDetails ? favourites.includes(selectedVehicleForDetails.id) : false}
        onToggleFavourite={handleToggleFavourite}
        onAddToCompare={(v) => {
          handleToggleCompare(v);
          setActiveTab("compare");
          setIsDetailsModalOpen(false);
        }}
        onOpenTestDrive={(v) => {
          setIsDetailsModalOpen(false);
          handleSelectVehicleForTestDrive(v);
        }}
        onOpenEMI={(v) => {
          setIsDetailsModalOpen(false);
          handleSelectVehicleForEMI(v);
        }}
        onAskAI={(prompt) => {
          setIsDetailsModalOpen(false);
          handlePromptSelect(prompt);
        }}
        onEditVehicle={(v) => {
          setIsDetailsModalOpen(false);
          handleOpenEditVehicle(v);
        }}
      />

      <TestDriveModal
        vehicle={selectedVehicleForTestDrive}
        isOpen={isTestDriveModalOpen}
        onClose={() => setIsTestDriveModalOpen(false)}
        language={language}
      />

      <VehicleAdminModal
        isOpen={isAdminModalOpen}
        onClose={() => setIsAdminModalOpen(false)}
        vehicleToEdit={vehicleToEdit}
        onSaveSuccess={handleSaveVehicleSuccess}
        onDeleteSuccess={handleDeleteVehicleSuccess}
      />

      <CommandPalette
        isOpen={isCommandPaletteOpen}
        onClose={() => setIsCommandPaletteOpen(false)}
        onSelectPrompt={handlePromptSelect}
        onNavigate={(tab) => {
          setActiveTab(tab);
          setIsCommandPaletteOpen(false);
        }}
      />

      <VoiceSettingsModal
        isOpen={isVoiceSettingsOpen}
        onClose={() => setIsVoiceSettingsOpen(false)}
        language={language}
        setLanguage={setLanguage}
      />

      <HelpModal
        isOpen={isHelpOpen}
        onClose={() => setIsHelpOpen(false)}
      />
    </div>
  );
}
