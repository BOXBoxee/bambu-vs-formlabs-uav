%% analyze_materials.m
% Zero-dependency MATLAB companion script for Bambu Lab FDM vs Formlabs SLA
% UAV material benchmarking (Ashby stiffness, anisotropy, Shore hardness).
%
% Mirrors the style of BOXBoxee/MATLAB-Data-Analysis.
% Run from repository root or matlab/ directory.

clear; clc; close all;

csvPath = fullfile('..', 'data', 'materials.csv');
if ~isfile(csvPath)
    csvPath = fullfile('data', 'materials.csv');
end
assert(isfile(csvPath), 'materials.csv not found. Run python3 -m src.run_pipeline first.');

T = readtable(csvPath, 'TextType', 'string');

isFDM = T.process == "FDM";
isSLA = T.process == "SLA";
isRigid = T.family ~= "Elastomer";

% Derived Ashby indices
E_xy = T.youngs_modulus_xy_mpa;
E_z  = T.youngs_modulus_z_mpa;
rho  = T.density_g_cm3;
M_spec = E_xy ./ rho;              % Specific stiffness [MPa / (g/cm^3)]
M_beam = sqrt(E_xy) ./ rho;        % Min-mass beam index
Z_ret  = (T.tensile_strength_z_mpa ./ T.tensile_strength_xy_mpa) * 100;

fprintf('=== Bambu Lab vs Formlabs UAV Material Summary ===\n');
fprintf('Rigid FDM mean Z-retention: %.1f%% (std %.1f%%)\n', ...
    mean(Z_ret(isFDM & isRigid)), std(Z_ret(isFDM & isRigid)));
fprintf('Rigid SLA mean Z-retention: %.1f%% (std %.1f%%)\n', ...
    mean(Z_ret(isSLA & isRigid)), std(Z_ret(isSLA & isRigid)));
fprintf('Highest specific stiffness: %s %s (%.0f MPa/(g/cm^3))\n', ...
    T.brand(M_spec == max(M_spec)), T.name(M_spec == max(M_spec)), max(M_spec));

%% Figure 1: Ashby Stiffness vs Density
figure('Color', '#0c1118', 'Name', 'Ashby Specific Stiffness');
ax = axes('Color', '#121a24', 'XColor', '#e8eef5', 'YColor', '#e8eef5');
hold on; grid on; ax.GridColor = [0.2 0.28 0.38];

scatter(rho(isFDM & isRigid), E_xy(isFDM & isRigid), 100, [0.06 0.73 0.51], 'filled', ...
    'MarkerEdgeColor', 'w', 'DisplayName', 'Bambu Lab FDM (XY)');
scatter(rho(isSLA & isRigid), E_xy(isSLA & isRigid), 100, [0.98 0.45 0.09], 'd', 'filled', ...
    'MarkerEdgeColor', 'w', 'DisplayName', 'Formlabs SLA (Isotropic)');

for i = find(isRigid)'
    text(rho(i) + 0.01, E_xy(i) * 1.05, T.name(i), 'Color', '#e8eef5', 'FontSize', 8);
end

set(gca, 'YScale', 'log');
xlabel('Density \rho (g/cm^3)', 'Color', '#e8eef5');
ylabel('Young''s Modulus E_{XY} (MPa)', 'Color', '#e8eef5');
title('UAV Ashby Chart: Bambu Lab FDM vs Formlabs SLA', 'Color', '#e8eef5');
legend('TextColor', '#e8eef5', 'Color', '#0f1720', 'Location', 'southeast');

%% Figure 2: Z-Strength Retention Bar Chart
idx = find(isRigid);
[~, ord] = sort(Z_ret(idx));
idx = idx(ord);

figure('Color', '#0c1118', 'Name', 'Anisotropy Z-Retention');
b = barh(Z_ret(idx));
b.FaceColor = 'flat';
for k = 1:numel(idx)
    if T.process(idx(k)) == "FDM"
        b.CData(k, :) = [0.06 0.73 0.51];
    else
        b.CData(k, :) = [0.98 0.45 0.09];
    end
end
set(gca, 'YTick', 1:numel(idx), 'YTickLabel', T.brand(idx) + " " + T.name(idx), ...
    'Color', '#121a24', 'XColor', '#e8eef5', 'YColor', '#e8eef5');
grid on; xline(90, '--w', 'Isotropic ~90%+');
xlabel('Z / XY Tensile Strength Retention (%)', 'Color', '#e8eef5');
title('Inter-Layer Z Anisotropy: FDM Layer Lines vs SLA Crosslinking', 'Color', '#e8eef5');
