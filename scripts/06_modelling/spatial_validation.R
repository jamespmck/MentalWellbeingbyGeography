# The estimand is an area above the training-area median of ABS modelled
# proportions. This is a diagnostic for spatial transfer, not measured demand.
predictor_columns <- c(
  "age_15_24_share", "age_65_plus_share", "need_assistance_core_activity_share",
  "unpaid_disability_assistance_share", "volunteer_share", "no_motor_vehicle_dwellings_share",
  "unemployment_rate", "median_weekly_household_income_census", "renting_households_share",
  "average_household_size_census"
)

check_fit <- function(fit) {
  if (!fit$converged || fit$rank != length(coef(fit)) || any(!is.finite(coef(fit))) ||
      any(fitted(fit) <= 1e-10 | fitted(fit) >= 1 - 1e-10)) {
    stop("Unstable model. Review training data before interpreting coefficients.")
  }
}

spatial_validation <- function(raw, root, out_dir) {
  area <- read.csv(file.path(root, "outputs/community/community_sa2.csv"), fileEncoding = "UTF-8-BOM")
  stopifnot(!anyDuplicated(area$code), !anyDuplicated(raw$sa2_code_2021),
            all(predictor_columns %in% names(raw)),
            !any(grepl("phn_any_12m|from_nsmhw|estimated_need", names(raw))))
  a <- area[match(raw$sa2_code_2021, area$code), ]
  stopifnot(all(a$any_status == "available"), all(is.finite(a$any_pct)),
            all(nzchar(a$phn)), !anyNA(a$phn))
  # Assign whole dominant PHNs to folds using size alone, largest first.
  sizes <- sort(table(a$phn), decreasing = TRUE)
  load <- rep(0, 5)
  fold <- integer(nrow(a))
  for (g in names(sizes)) {
    i <- which.min(load)
    fold[a$phn == g] <- i
    load[i] <- load[i] + sizes[[g]]
  }
  stopifnot(all(fold > 0), all(load > 0))
  results <- list()
  coefficients <- list()
  for (i in seq_along(load)) {
    test <- fold == i
    stopifnot(!length(intersect(a$phn[test], a$phn[!test])))
    cut <- median(a$any_pct[!test])
    y <- as.integer(a$any_pct > cut)
    x <- raw[, predictor_columns, drop = FALSE]
    for (k in names(x)) {
      missing <- is.na(x[[k]])
      if (any(missing[!test])) x[[paste0(k, "__missing_unknown")]] <- as.integer(missing)
      x[[k]][missing] <- median(x[[k]][!test], na.rm = TRUE)
    }
    x <- as.data.frame(scale(x, center = colMeans(x[!test, ]), scale = sapply(x[!test, ], sd)))
    if (any(!is.finite(as.matrix(x)))) stop("Unusable training predictor")
    fit <- glm(y ~ ., data = data.frame(y = y[!test], x[!test, ]), family = binomial())
    check_fit(fit)
    eta <- predict(fit, x[test, ], type = "link")
    prob <- plogis(eta)
    observed <- y[test]
    calibration <- glm(observed ~ eta, family = binomial())
    check_fit(calibration)
    results[[i]] <- data.frame(
      fold = i, held_out_phns = paste(sort(unique(a$phn[test])), collapse = " "),
      train_n = sum(!test), test_n = sum(test), threshold_pct = cut,
      auc = auc_binary(observed, prob), brier = mean((observed - prob)^2),
      baseline_brier = mean((observed - mean(y[!test]))^2),
      calibration_intercept = unname(coef(calibration)[1]),
      calibration_slope = unname(coef(calibration)[2])
    )
    coefficients[[i]] <- data.frame(fold = i, feature = names(coef(fit)),
                                    standardised_log_odds = unname(coef(fit)))
  }
  report <- do.call(rbind, results)
  write.csv(report, file.path(out_dir, "spatial_validation.csv"), row.names = FALSE)
  write.csv(do.call(rbind, coefficients), file.path(out_dir, "fold_coefficients.csv"), row.names = FALSE)
  # Use the first predefined fold for the detailed coefficient and prediction reports.
  list(training = which(fold != 1), y = as.integer(a$any_pct > report$threshold_pct[1]),
       cutoff = report$threshold_pct[1])
}
